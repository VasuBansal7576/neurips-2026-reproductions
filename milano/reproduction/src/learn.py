"""Independent implementation of the released Table 1 v1 settings.

Training and inference are offline. Coupling and random draws retain the
reference NumPy/POT semantics. Every minibatch is one update.
"""
from __future__ import annotations

import io
import json
from time import perf_counter

import numpy as np
import ot
from scipy.optimize import linear_sum_assignment
import torch
from torch import nn

from milano import annulus, sample_target
from score import in_disc

EPOCHS = 3000
BATCH = 2048
PILOT = 32


def architecture(width=256, depth=12):
    layers = []
    for j in range(depth):
        layers.extend((nn.Linear(width if j else 3, width), nn.SiLU()))
    return nn.Sequential(*layers, nn.Linear(width, 2))


def integrate(net, points, steps):
    """Classical RK4. Called with gradients for the training penalty."""
    h = 1.0 / steps

    def rhs(time, xy):
        col = xy.new_full((len(xy), 1), time)
        return net(torch.cat((col, xy), dim=1))

    y = points
    for j in range(steps):
        t = j*h
        a = rhs(t, y)
        b = rhs(t + h/2, y + (h/2)*a)
        c = rhs(t + h/2, y + (h/2)*b)
        d = rhs(t + h, y + h*c)
        y = y + (h/6) * (a + 2*b + 2*c + d)
    return y


def pair(source, targets):
    if len(source) != len(targets):
        raise ValueError("Expected a square matching problem")
    costs = ot.dist(source, targets, metric="sqeuclidean")
    costs /= max(float(costs.max()), 1.e-12)
    weights = np.ones(len(source)) / len(source)
    plan, info = ot.sinkhorn(weights, weights, costs, reg=.05, log=True)
    t = perf_counter()
    rows, cols = linear_sum_assignment(plan, maximize=True)
    dur = perf_counter() - t
    if not np.array_equal(rows, np.arange(len(rows))) or len(np.unique(cols)) != len(rows):
        raise RuntimeError("Non-bijective OT assignment")
    return cols, int(info['niter'])+1, float(info["err"][-1]), dur


def npz(**arrays):
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    return stream.getvalue()


class Fit:
    def __init__(self, target, seed, device, *, width=256, depth=12, batch=BATCH):
        torch.manual_seed(seed)
        self.target, self.seed, self.device = target, seed, device
        self.batch = batch
        self.net = architecture(width, depth).to(device)
        self.opt = torch.optim.Adam(self.net.parameters(), lr=.002)
        self.sched = torch.optim.lr_scheduler.CosineAnnealingLR(self.opt, T_max=EPOCHS)
        self.steps = 0

    def tensor(self, x):
        return torch.as_tensor(x, device=self.device, dtype=torch.float32)

    def update(self, pair_fn=pair):
        start = perf_counter()
        e = self.steps
        z = annulus(self.batch, 1000*e+self.seed)
        x = sample_target(self.target, self.batch, 1000*e+self.seed+1)
        order, iters, err, hungarian_s = pair_fn(z, x)
        data_seconds = perf_counter() - start
        u, v = self.tensor(z), self.tensor(x[order])
        t = torch.rand((self.batch,), device=self.device)[:, None]
        predicted = self.net(torch.cat((t, (1-t)*u + t*v), dim=1))
        cfm = (predicted - (v-u)).square().mean()
        endpoint = integrate(self.net, u, 8)
        gap = torch.linalg.norm(endpoint - self.tensor([.19, .03]), dim=1)
        penalty = torch.clamp(.15 - gap, min=0).square().mean()
        loss = cfm + 5 * penalty
        lr = self.opt.param_groups[0]["lr"]
        self.opt.zero_grad()
        loss.backward()
        norm = nn.utils.clip_grad_norm_(self.net.parameters(), 1., error_if_nonfinite=True)
        self.opt.step()
        self.sched.step()
        self.steps += 1
        record = dict(step=self.steps, loss=loss.item(), cfm=cfm.item(), penalty=penalty.item(),
                      grad_norm=norm.item(), lr=lr, jitter_hits=int(in_disc(x.astype("float64")).sum()),
                      sinkhorn_iters=iters, sinkhorn_stop_error=err,
                      assignment_s=hungarian_s, sampling_ot_s=data_seconds)
        if self.device == 'cuda':
            torch.cuda.synchronize()
        record['step_s'] = perf_counter() - start
        return record

    @torch.no_grad()
    def predict(self, latent):
        self.net.eval()
        out = integrate(self.net, self.tensor(latent), 30).cpu().numpy()
        self.net.train()
        if not np.isfinite(out).all():
            raise FloatingPointError("Non-finite map output")
        return out.astype('float64')

    def checkpoint(self, training=False):
        """Only arrays and JSON. No pickle or executable model object."""
        data = {f'w_{k}': t.detach().cpu().numpy() for k,t in self.net.state_dict().items()}
        meta = dict(seed=self.seed, steps=self.steps, training=training, batch=self.batch)
        if training:
            opt = self.opt.state_dict()
            meta.update(scheduler=self.sched.state_dict(), groups=opt["param_groups"])
            for ix, state in opt["state"].items():
                for name,t in state.items():
                    data[f'opt_{ix}_{name}'] = t.detach().cpu().numpy()
            data["cpu_rng"] = torch.get_rng_state().numpy()
            if self.device == "cuda":
                data["gpu_rng"] = torch.cuda.get_rng_state().numpy()
        data["metadata"] = json.dumps(meta)
        return npz(**data)

    def restore(self, blob, *, resume):
        with np.load(io.BytesIO(blob), allow_pickle=False) as d:
            meta = json.loads(str(d["metadata"]))
            if self.seed != meta["seed"] or meta["batch"] != self.batch:
                raise ValueError("Checkpoint seed or batch mismatch")
            if resume and not meta["training"]:
                raise ValueError("Not a training checkpoint")
            self.steps = meta["steps"]
            self.net.load_state_dict({k: torch.from_numpy(d[f'w_{k}'])
                                      for k in self.net.state_dict()})
            if resume:
                optimizer = {"param_groups":meta["groups"], "state":{}}
                for i in meta["groups"][0]["params"]:
                    optimizer["state"][i] = {
                        k:torch.from_numpy(d[f'opt_{i}_{k}']) for k in ("step","exp_avg","exp_avg_sq")}
                self.sched.load_state_dict(meta["scheduler"])
                self.opt.load_state_dict(optimizer)
                torch.set_rng_state(torch.from_numpy(d["cpu_rng"]))
                if self.device == "cuda":
                    torch.cuda.set_rng_state(torch.from_numpy(d["gpu_rng"]))
                if self.sched.last_epoch != self.steps or self.sched.get_last_lr()[0] != self.opt.param_groups[0]["lr"]:
                    raise ValueError("Training state inconsistent")

"""Verify that packed and original shuffled loaders give identical samples, RNG and optimizer updates."""
from pathlib import Path
import sys,copy,torch
from torch.utils.data import ConcatDataset,DataLoader
from acquire import verify
root=Path(sys.argv[1])
verify(root)
sys.argv[1:]=[str(root/'source'),str(root/'control')]
import train as t
w=t.w
from evaluate import test_terms
test_terms()
d=ConcatDataset([w.NormalizedDataset(w.MiniGridDynamicsDataset(w.BASE_DATA_PATH)),w.NormalizedDataset(w.PseudoLabeledSubset(t.pool,list(range(100)),{}))])
torch.manual_seed(997)
m=w.WorldModel((6,6,3),7)
def trial(loader):
    torch.manual_seed(42)
    batches=list(loader)
    model=copy.deepcopy(m)
    w.train_one_round(model,loader,device='cpu',epochs=2,lr=.0001,forward_carried_loss_weight=10,train_from_scratch=False,freeze_model_for_active_learning_fn=w.freeze_model_for_active_learning)
    return batches,model.state_dict(),torch.get_rng_state()
a,b,c=trial(DataLoader(d,batch_size=64,shuffle=True))
x,y,z=trial(t.packed(d,batch_size=64,shuffle=True))
assert len(a)==len(x)==5
assert all(torch.equal(j[k],q[k]) for j,q in zip(a,x) for k in j)
assert all(torch.equal(b[k],y[k]) for k in b) and torch.equal(c,z)
print('Matched 300 samples, every weight after 10 Adam updates and RNG bytes. Analytic loss controls passed.')

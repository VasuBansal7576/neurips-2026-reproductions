// No model, network or server. A single worker opens one local native workflow store.
import { readSync, writeSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createWorkflow, createStep } from "@mastra/core/workflows";
import { Mastra } from "@mastra/core/mastra";
import { LibSQLStore } from "@mastra/libsql";
import { z } from "zod";

const phase = process.argv[2];
if (!["start", "replace", "retry", "inspect"].includes(phase)) throw Error("unknown phase");

const send = msg => writeSync(1, JSON.stringify(msg) + "\n");
const input = z.object({v: z.number().int().positive()});
const ready = input.extend({prepared: z.number().int().positive()});
const receipt = z.object({
  attempt: z.number().int().positive(),
  status: z.enum(["committed", "reused", "rejected"]),
  receipt: z.number().int().nonnegative()
});

function receive() {
  // One short blocking RPC. On either injected cut the process dies here.
  const buffer = Buffer.alloc(4096);
  let used = 0;
  while (used < buffer.length) {
    const n = readSync(0, buffer, used, buffer.length - used, null);
    if (!n) throw Error("receiver disconnected");
    used += n;
    if (buffer[used - 1] === 10) return receipt.parse(JSON.parse(buffer.toString("utf8", 0, used)));
  }
  throw Error("reply too long");
}

const prepare = createStep({
  id: "prepare", inputSchema: input, outputSchema: ready,
  execute: async ({inputData}) => ({v: inputData.v, prepared: inputData.v})
});
const dispatch = createStep({
  id: "dispatch", inputSchema: ready, outputSchema: receipt,
  execute: async ({inputData}) => {
    if (inputData.v !== inputData.prepared) throw Error("bad checkpoint");
    send({event: "intent", v: inputData.v});
    return receive();
  }
});
const delivery = createWorkflow({
  id: "delivery", inputSchema: input, outputSchema: receipt
}).then(prepare).then(dispatch).commit();
const storage = new LibSQLStore({
  id: "leasebench", url: pathToFileURL(resolve("workflow.db")).href
});
const mastra = new Mastra({storage, workflows: {delivery}, logger: false});
const workflow = mastra.getWorkflow("delivery");

async function view() {
  const jobs = {};
  for (const v of [1, 2]) {
    const snapshot = await workflow.getWorkflowRunById("v" + v);
    if (!snapshot) continue;
    const {status, steps, activeStepsPath, payload, result} = snapshot;
    const reply = steps?.dispatch?.output ?? null;
    if (status === "success" && !["attempt", "receipt", "status"].every(
      key => reply && reply[key] === result?.[key])) throw Error("checkpoint result disagrees");
    jobs[v] = {
      v: payload?.v ?? null, prepared: steps?.prepare?.output?.prepared ?? null,
      reply, native: {status, activeStepsPath: activeStepsPath ?? {}}
    };
  }
  return jobs;
}

try {
  send({event: "open", jobs: await view()});
  if (phase !== "inspect") {
    const v = phase === "replace" ? 2 : 1;
    const run = await workflow.createRun({runId: "v" + v});
    const result = phase === "retry"
      ? await run.restart()
      : await run.start({inputData: {v}});
    if (result.status !== "success") throw Error("unexpected result " + result.status);
    send({event: "done", reply: result.result, jobs: await view()});
  }
} catch (error) {
  if (error.id !== "WORKFLOW_RESTART_RUN_OWNED") throw error;
  send({event: "refused", reason: error.id});
  process.exitCode = 75;
} finally {
  await storage.close?.();
}


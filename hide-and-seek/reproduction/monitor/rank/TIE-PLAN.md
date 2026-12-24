# Follow-up check of ranks at the first observation

This check follows inspection of pairs.csv. In particular, Past/Cycle partition 1 had ties in all 1,483 held-out task-matched pairs at the peak through action 100. Past/Replace on the same partition had 1,474 ties. This check is exploratory. We retain all tasks and both summary functions.

For every sampler and partition compare C and D in each held-out task. With a common empty-window score s, a later peak x becomes max(x,s). A monotone transformation cannot reverse a strict comparison or break any tie. Derive newly tied correct and incorrect pairs from the two vote totals. Also compare individual pair outcomes in memory and check the same counts using direct threshold comparisons. Test whether complete ties imply a constant maximum at the empty score. For groups with no old ties, the number of new ties must be the product of the numbers of failures and successes whose later peaks do not exceed s. Verify that special case privately. Publish aggregates only.

Check the accounting against all ties in a small exhaustive table. Prove the paired prediction about the partition with complete ties. Do not subtract the prefix in any original model result, adjust any training, or interpret an improvement in ranking from tied pairs as improved unique discrimination. Include all partitions even if their signs disagree.

# SubNetGenesis IV · Testing a proposed rule change

A simulated queue charges a premium for one kind of job. The initial 16 rules assume a fixed connection between that kind and another service cost. If two measurements eliminate every rule, Genesis IV can change which kind pays the premium. It generates possible edits and asks up to three further questions to distinguish them. A unique proposal must predict all completion times in two new mixed queues before it can be used.

## What counts as a successful revision?

- In one world the original rule is identifiable and must be retained. In another the evidence cannot distinguish two rules. Both must remain possible.
- Two worlds can be repaired with the permitted edit. Each must yield 625 exact predictions on separate validation queues.
- In a fifth world a plausible repair fits the earlier measurements but fails both mixed challenges. It must be withdrawn.
- In the last world no allowed repair fits. The policy must withhold its forecasts.

The unchanged model family receives every observation seen by the revision policy. An exact hit requires a single forecast of all four completion times matching the observed vector. A forecast set that includes the truth but retains alternatives counts towards coverage only. Withholding contributes zero to both counts. The frozen test requires 1,250 additional exact hits over the original family across 3,750 validation queues. It measures recovery after abstention in a deterministic simulator. The permitted edit and the failure cases are deliberately bounded.

The trusted runner stores the proposal map before the challenges. It then sends the forecast digest to the host before running the validation queues. These records support replay. A party with control of the host could fabricate chronology.

## Ubuntu operator

Use the provided pinned command from a fresh directory as the normal Multipass user. The Ubuntu host needs KVM, four CPUs, 6 GiB available memory and 10 GiB free disk. One disposable Ubuntu 24.04 VM uses 4 CPUs, 4 GiB memory and 8 GiB disk. The guest experiment uses a loopback-only namespace. Host provisioning may need an image download.

Keep the host awake. Ctrl+C stops the watcher only. The printed workspace contains runner.log and status.json. Return the one archive inside attach privately, even on STOPPED. Leave its name unchanged. It includes the operator SHA-256. The parent directory retains the original archive and checksum file. Keep the directory until acceptance. Do not rerun an eligible attempt. If ownership validation fails the VM may be retained for inspection.

## Evidence review

Use a fresh directory. Preserve the original return filename and copy the archive to SubNetGenesisIV-Return.tar.gz for replay. Use the operator digest encoded in the filename, or obtain the checksum sidecar if the filename was lost. This detects accidental transfer changes and does not authenticate the sender. Verify both against the independently supplied digests KIT_SHA and RETURN_SHA. Extract the trusted ZIP into kit. Never execute code from the return.

    python3 -IB kit/first.py SubNetGenesisIV-rc1.zip "$KIT_SHA" SubNetGenesisIV-Return.tar.gz "$RETURN_SHA" sealed
    sha256sum sealed/formal.json

Record the independent first verdict before comparing it with Engineering.

    python3 -IB kit/review.py SubNetGenesisIV-rc1.zip "$KIT_SHA" SubNetGenesisIV-Return.tar.gz "$RETURN_SHA" comparison
    cmp sealed/formal.json comparison/score1.json
    cat comparison/comparison.json

Inspect empirical_pass in the sealed score and the control results, custody, cleanup and agreement in the comparison. See comparison/decisions.md for branch explanations and ANCHOR.md for acceptance. Keep the return and its derivatives outside Git.

# Security policy

Report sensitive problems privately to the repository owner through GitHub private vulnerability reporting when available. Otherwise open a minimal issue asking for a private channel without publishing technical details. Never include real keys, private source or customer data.

The public app renders untrusted repository data. Its static export must never include a model endpoint, credential prompt or GitHub write token. Saved workspaces are plaintext on the current browser profile. Remove them from My contributions when finished and secure exported snapshots separately.

The downloaded helper executes the command you specify. It does not isolate it. Review all dependencies and scripts and use a disposable environment with no credentials. Treat local evidence, third-party patches and generated model outputs as untrusted until independently checked.

# Security and maintenance for the 1.4 preview

## Reporting

Use a private channel agreed with the maintainer. If the [repository's security page](https://github.com/bally65/FPlusPlus/security) offers private reporting, use it. No monitored mailbox, response-time agreement or independent audit is asserted for this local snapshot.

Include the source version or manifest hash, platform, compiler versions, expected behavior, actual diagnostic and the smallest safe reproducer that demonstrates the problem. Remove tokens, private datasets, proprietary models, personal paths and unrelated trace events. Keep sensitive details out of public issues.

## Proposed triage procedure

1. Record a report identifier and scope. Check the current preview in a disposable working directory and determine which released versions or backends are affected.
2. Give immediate priority to silent wrong results, memory lifetime errors, unexpected code execution and a package integrity check accepting mismatched input. For a confirmed case, pause distribution of the affected build and document any verified mitigation. Do not copy the report into the release archive.
3. Add a minimal failing regression. Correct the affected path and repeat the tests on affected platforms. Recheck the ordinary build as well as instrumented and cached modes. Treat a race or a silent numerical difference as open until reproduced and resolved or explicitly excluded from the support matrix.
4. Generate a new version and manifest. Never silently replace a prior release. Rebuild from the ZIP, verify checksums and issue a fresh inventory and signature. Identify affected versions, effects, fixed version and remaining limitations in the advisory after coordination with the reporter.

This is the process proposed for local release candidates. A public support period or a service-level commitment requires a named maintainer and a confirmed reporting channel.

## Trust boundaries

- Review source and package authors before building or running. Compilers, native libraries, numerical providers and user programs have the permissions of the local account. Use an isolated OS account or VM for unfamiliar code.
- `--deny-unsafe` denies source-level `unsafe` declarations, `unsafe_bytes(...)` reads and explicit `--link` objects. It also examines imported source. Existing standard-library modules using those operations require deliberate trust. Ordinary file I/O, resource use and compiler-generated native instructions remain possible. The option is a source policy, not a sandbox.
- Keep `FPLUS_BUILD_DIR` in a directory controlled by the current account. The executable cache checks its contents before reuse. An attacker who can replace both a file and its recorded hash is outside this integrity model.
- Raw pointers, callback signatures, native tensor buffers, system services and lifecycle rules are documented in [interoperability](examples/interop/README.md) and [the runtime guide](docs/runtime.md). The F++ runtime cannot enforce behavior inside independently linked native code.
- [Local signature instructions](tools/release/README.md) explain what the test signature and fingerprint establish. The release process must use an accountable maintainer key before presenting a signature as author identification.

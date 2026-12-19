# Preview 12 replay inputs

The stored compiler and packer files also preserve the exact inputs for the previous bootstrap and model checks. The current commands compile the new F++ sources. The archive is read only for byte comparison.

These non-executable `.source` files are byte-for-byte copies of the public files at [1a59f219](https://github.com/bally65/FPlusPlus/tree/1a59f2197210691ce689554ce4e6864a8e873607) that have since changed. They keep the original input digests verifiable offline without relabeling older benchmarks. Unchanged inputs are read from their original locations. Run `python3 -B tools/report/verify.py` to check the previous reports. The current source manifest, fresh builds and M1 measurements are separate checks.

# P5c third-party parts

Evaluation only. Nothing here is a shipping approval; shipping any of it is a separate decision (P7). None of it enters
`facade-copilot` or the product path. The pins and hashes are in `acquire.py`, and each run's `acquisition.json` records them.

| Part | Where it comes from | Licence, from its own notices |
|---|---|---|
| libigl | github.com/libigl/libigl, tag v2.4.0, commit 66b3ef2253e765d0ce0db74cec91bd706e5ba176 | File headers MPL-2.0, including `copyleft/comiso/miq.cpp`, which includes GPL CoMISo headers |
| CoMISo | github.com/libigl/CoMISo, commit 536440e714f412e7ef6c0b96b90ba37b1531bb39, the one libigl's recipe names | GPL-3.0 |
| gmm 4.2 | bundled in CoMISo, `ext/gmm-4.2` | LGPL-3.0-or-later with exceptions |
| Eigen | gitlab.com/libeigen/eigen, tag 3.3.7, commit 21ae2afd4edaa1b69782c67a54182d34efe43f9c | MPL-2.0 for the parts used, with the notices in its `COPYING.README` |
| Accelerate | macOS system framework | Apple system library |

**The built program `miq_driver` is treated as GPL-3.0,** because it compiles in CoMISo. It stays in `runs/_tools/` (git-ignored)
and is not distributed. `miq_driver.cpp` is our own file, and it calls GPL code. **For the user:** if this repository is made
public, treat that file accordingly, or keep it out. That choice has not been made.

CoMISo's `ext/OpenBLAS-*` folder holds prebuilt Windows files. They are never used.

How far authenticity goes: the check is the full commit hash over HTTPS from each project's own repository. No signature or
separate checksum was available in what was acquired. That is judged adequate for this local, isolated evaluation, and it
would not be enough to ship.

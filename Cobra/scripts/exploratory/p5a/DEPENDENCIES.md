# P5a third-party parts

Nothing here is a shipping approval; shipping any of it is a separate decision (P7).

| Part | Where it comes from | Licence |
|---|---|---|
| Directional | github.com/avaxman/Directional, commit 25738730958f0bfa68289ae628a5cd3c4b719d61, local clone in `runs/_tools/Directional`, unmodified | MPL-2.0 |
| Eigen | bundled with Directional, `external/eigen` | MPL-2.0, with the third-party notices in its `COPYING.README` |
| `integrate_weighted.h` | modified copy of Directional's `integrate.h`; the change is stated at its top | MPL-2.0 |
| `polygonal_write_OFF.h` | libhedra; no longer used by the drivers, kept because this project does not delete files without approval | MPL-2.0 |
| GMP, GMPXX | installed at `/usr/local`, linked for exact meshing | LGPL-3.0-or-later or GPL-2.0-or-later |

No GPL-only part. SaddlePoint, libigl and CoMISo are not used.

How the mesher converts numbers: `mesher()` calls `init()` with its defaults, `MesherData.exactResolution`
is unused, and under `USE_GMP_ENABLED` each double converts directly to an exact rational.

# T4 local original K036 qualification

This branch is a local alternative to the blocked public Center run 45952015270. No private Actions, no automatic CI on this branch, no release acceptance. It shares the original reconstruction, build, archive identity and product recipe witness with the existing Center qualification. The only added route supplies exact local Git inputs. No private source files or built artifacts are committed here.

Use an already authorized local clone of Faust-S/T2, Faust-S/T3 and Faust-S/knowledge on Linux or WSL. Fetch the exact revisions through the owner's normal authorized Git access if they are missing. Do not put a PAT, private key or source archive in this repository. The launcher reads local Git objects only; it does not fetch or read mutable worktrees. Node 22.16.0, Python 3.11 (available as python as well), Git, npm and OpenSSL are required for the full qualification. Locked npm installation needs registry access.

From the root of this Center branch:

```sh
python3 qualification/t4-native-pilot/qualify_local.py --t2-checkout /path/to/T2 --t3-checkout /path/to/T3 --core-checkout /path/to/knowledge --preflight-only
python3 qualification/t4-native-pilot/qualify_local.py --t2-checkout /path/to/T2 --t3-checkout /path/to/T3 --core-checkout /path/to/knowledge --qualify
```

Preflight checks the original packaging parent/delta, exact commit/tree, all selected regular Git blobs and their hashes. Full qualification additionally runs native owner regressions (including original mixed Vault, dedicated key custody and live key evidence in both native roles), real mutual TLS startup and original peer-history carrier tests, original K036 reconstruction, locked builds, the exact candidate archive hash, and converged corporate roundtrip and pilot recipe tests on original Runtime. The previous exact source regression is reused as in the Center recipe. Temporary source/build trees and the credential-free build home are removed at the end. Only bounded result codes and test counts are printed. The native qualification remains an original-source test, not an installed Windows GUI or real two-device test.

Exact pins: T2 packaging c28e01876f3230307b7f20449f7ef54374367c93 (parent 4e4ad5c5e566a74f24243b9d0744a6d64652a199), T3 owner ca86c20f819782f21b2ef98297cebe776c918bf5, knowledge 42c455b4c2b1d80a42b4510900f951b90a09dda6. Candidate archive SHA-256 5320dcb6c42d5fca410880677c8a8b595d4c9a2a6cedf51089b5f60f4ceeb52a. No mutable release pin is promoted.

Local launcher tests: Python 10/10; Node 5/5 (synthetic Git/descriptor fixtures); witness syntax PASS. Full original peer-history carrier suite, original private Kernel qualification and original three-checkout preflight NOT_RUN in this environment; no locally authorized clones available. Ordinary graph exchange does not require five independent additional mutation grants; the optional-mutation test is included in the same owner run. The first installed candidate uses DB8; DB9 is not a first release gate. The corrected DB8 artifact is pending separate T2 acceptance. The fixed profile and full existing native owner tests are included once in the integrated local qualification. Only launcher fixtures have been executed locally; no claim of installed readiness.

The candidate also includes original pilot employee enrollment, device key custody and key lifecycle regression. The local launcher keeps those tests in the same grouped qualification; it does not send private source to Actions.

First-use preparation: the local Admin owner can export the original signed Registry before network admission. Build the private Admin owner with `-BuildCenter -PrepareT4Pilot` for this separate, ordinary T3 passport stage. The later installed network profile requires a real provider; original business Workspace must exist and local technical Workspace creation needs explicit preparation confirmation. No physical deployment or private CI run is implied by these pins.

Native self-hosted transport: the selected HTTPS endpoint derives the existing indexed topology. The private native owner binds endpoint, leaf certificate, peer certificates and transport credentials; CurrentUser DPAPI is required for persisted Windows settings. Qualification of the Core transport on Apache does not establish a working installed Windows product. Original baseline, phase and dependency evidence providers and full native activation remain unqualified.

### Original fresh Workspace baseline

The first installed pilot uses one-way original signed Exchange of an empty SOURCE business Workspace into the independently created empty RECIPIENT Workspace. Native Admin preparation derives the exact source creation anchor from original history with prepareFreshWorkspaceBaseline:true and explicit confirmation. The original K036 Kernel writes iwxa.import.applied, service iwxa.kernel, and the recipient's local creation and import receipt do not belong to the source cursor. No return import is required. The receipt must show exactly one imported Event, zero subject/asset/relation/schema changes; first admission independently reads empty Object and Asset sets and unchanged evidence. Existing shared creation-prefix profiles remain supported.

Public original accepted K036 Runtime, physical ZIP and independent fake-indexeddb platform roundtrip: PASS in run 46053009571 (one-way import and cold readback). Component and signed relay baseline: 63/63 and 2/2 PASS, same run. The current pin adds the modeled full native transfer regression to the same executable code. The fourth original Kernel recipe is mandatory in this local exact candidate qualification. The corrected unaccepted K036 candidate full run, actual signed owner startup, installed Windows DPAPI and two-device pilot remain unqualified. No release pin is promoted.

Route-key selection qualification (2026-11-28): public Core run 46156078526, 3/3 actual signed Registry lifecycle and route-key tests; exact private T3 product/Admin composition tests, 37/37 in isolated V8 with modeled external owner ports and adapted Node helpers. These are working pins only. Full local reconstruction, Windows DPAPI, installed startup and two-node pilot remain unqualified.

2026-11-29: native owner route readback and enrollment-based scope selection updated. Exact private composition modules exercised with adapted V8 test fixtures: 36/36 PASS (7 new tests). Actual Windows DPAPI and installed startup remain NOT_RUN. No release pin promotion.

2026-11-29: canonical installed Relay mutation lease and built-in native TLS receiver lifecycle. Public knowledge run 46279853154: Linux 94/94 (including 17 real TLS tests); Windows 77/77 (without Linux TLS job). Exact private composition 37/37 product and 9/9 Admin in isolated V8 with adapted Node helpers and modeled external ports. Native installed startup, full exact corrected K036 qualification, DPAPI and physical pilot remain NOT_RUN. Only working pins updated.

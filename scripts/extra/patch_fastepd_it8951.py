"""Shrink FastEPD's IT8951 scratch buffer so the Author Clock AC-02A fits in 2 MB of PSRAM.

FastEPD's setPanelSize() allocates a full-frame LUT buffer (pTemp, width * height / 4 bytes) for every
panel. For a 1872x1404 IT8951 panel that is 657 KB on top of the 1.3 MB frame buffer, which leaves
nothing of the AC-02A's 2 MB PSRAM for the downloaded image. The IT8951 path (and TRMNL's PNG
renderer) only uses pTemp one row at a time, so this env allocates one row's worth instead.

Patches the env's own copy of FastEPD under .pio/libdeps/<env>, so other envs are untouched. It is
idempotent and stops the build if the expected FastEPD source line isn't found (e.g. after a FastEPD
pin bump), rather than silently building with the full-size buffer.

Runs as a "pre:" extra_script; PlatformIO installs lib_deps before running the build scripts.
"""

from pathlib import Path

Import("env")  # noqa: F821

MARKER = "/* trmnl: it8951 row-sized pTemp */"
ORIGINAL = (
    "pState->pTemp = (uint8_t *)heap_caps_aligned_alloc(16, (pState->width * pState->height) / 4, "
    "MALLOC_CAP_SPIRAM); // LUT data"
)
PATCHED = (
    "pState->pTemp = (uint8_t *)heap_caps_aligned_alloc(16, (pState->iPanelType == BB_PANEL_IT8951) ? "
    "((pState->width > pState->height ? pState->width : pState->height) + 16) : "
    "(pState->width * pState->height) / 4, MALLOC_CAP_SPIRAM); // LUT data " + MARKER
)


def _fail(message):
    print(f"Error: patch_fastepd_it8951: {message}")
    env.Exit(1)


def _find_fastepd_source():
    libdeps = Path(env.subst("$PROJECT_LIBDEPS_DIR")) / env.subst("$PIOENV")
    matches = sorted(libdeps.glob("*/src/FastEPD.inl"))
    if not matches:
        _fail(f"FastEPD not found under {libdeps}; run `pio pkg install -e {env.subst('$PIOENV')}` and build again")
    if len(matches) > 1:
        _fail(f"more than one FastEPD found: {', '.join(str(m) for m in matches)}")
    return matches[0]


def _patch(source):
    text = source.read_text(encoding="utf-8")
    if MARKER in text:
        return
    count = text.count(ORIGINAL)
    if count != 1:
        _fail(f"expected 1 pTemp allocation to patch in {source}, found {count}; FastEPD changed?")
    source.write_text(text.replace(ORIGINAL, PATCHED), encoding="utf-8")
    print(f"patch_fastepd_it8951: row-sized IT8951 pTemp in {source}")


_CLEAN_TARGETS = {"clean", "cleanall", "fullclean"}
_targets = set(COMMAND_LINE_TARGETS)  # noqa: F821
# A clean-only run happens before PlatformIO installs lib_deps, and doesn't compile FastEPD anyway
if not (_targets and _targets <= _CLEAN_TARGETS):
    _patch(_find_fastepd_source())

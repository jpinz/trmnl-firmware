"""Patches FastEPD's IT8951 support for the Author Clock AC-02A.

1. Row-sized scratch buffer. FastEPD's setPanelSize() allocates a full-frame LUT buffer (pTemp,
   width * height / 4 bytes) for every panel. For a 1872x1404 IT8951 panel that is 657 KB on top of the
   1.3 MB frame buffer, which leaves nothing of the AC-02A's 2 MB PSRAM for the downloaded image. The
   IT8951 path (and TRMNL's PNG renderer) only uses pTemp one row at a time, so this env allocates one
   row's worth instead.
2. 180-degree rotation. The AC-02A's panel is mounted upside down. FastEPD's setRotation() only covers
   its own drawing functions (TRMNL's PNG/JPEG renderers write straight into the frame buffer), and the
   IT8951's own rotation doesn't work with FastEPD's packed 1-bit mode. So when FASTEPD_IT8951_ROTATE_180
   is defined, a full update turns the frame buffer around in place just before sending it to the
   IT8951, and back afterwards.

Patches the env's own copy of FastEPD under .pio/libdeps/<env>, so other envs are untouched. Each patch
is idempotent, and the build stops if the expected FastEPD source isn't found (e.g. after a FastEPD pin
bump), rather than silently building without it.

Runs as a "pre:" extra_script; PlatformIO installs lib_deps before running the build scripts.
"""

from pathlib import Path

Import("env")  # noqa: F821

PTEMP_MARKER = "/* trmnl: it8951 row-sized pTemp */"
PTEMP_ORIGINAL = (
    "pState->pTemp = (uint8_t *)heap_caps_aligned_alloc(16, (pState->width * pState->height) / 4, "
    "MALLOC_CAP_SPIRAM); // LUT data"
)
PTEMP_PATCHED = (
    "pState->pTemp = (uint8_t *)heap_caps_aligned_alloc(16, (pState->iPanelType == BB_PANEL_IT8951) ? "
    "((pState->width > pState->height ? pState->width : pState->height) + 16) : "
    "(pState->width * pState->height) / 4, MALLOC_CAP_SPIRAM); // LUT data " + PTEMP_MARKER
)

FLIP_HELPER_MARKER = "/* trmnl: it8951 flip helper */"
FLIP_HELPER_ORIGINAL = "int bbepFullUpdate(FASTEPDSTATE *pState, int iClearMode, bool bKeepOn, BB_RECT *pRect)\n{\n"
FLIP_HELPER_PATCHED = (
    "#ifdef FASTEPD_IT8951_ROTATE_180 " + FLIP_HELPER_MARKER + "\n"
    "// Turns the frame buffer around 180 degrees in place: the pixel order of the whole buffer reverses,\n"
    "// so the bytes swap end for end and the pixels inside each byte reverse too\n"
    "static inline uint8_t bbepIT8951FlipByte(int iMode, uint8_t v)\n"
    "{\n"
    "    if (iMode == BB_MODE_4BPP) return (uint8_t)((v >> 4) | (v << 4));\n"
    "    if (iMode == BB_MODE_2BPP) return (uint8_t)(((v & 0x03) << 6) | ((v & 0x0c) << 2) | ((v & 0x30) >> 2) | (v >> 6));\n"
    "    return ucMirror[v];\n"
    "}\n"
    "\n"
    "static void bbepIT8951Flip180(FASTEPDSTATE *pState)\n"
    "{\n"
    "    int iPitch;\n"
    "    uint8_t *s, *e, a;\n"
    "    if (pState->mode == BB_MODE_4BPP) iPitch = (pState->native_width + 1) / 2;\n"
    "    else if (pState->mode == BB_MODE_2BPP) iPitch = (pState->native_width + 3) / 4;\n"
    "    else iPitch = (pState->native_width + 7) / 8;\n"
    "    s = pState->pCurrent;\n"
    "    e = &s[iPitch * pState->native_height - 1];\n"
    "    while (s < e) {\n"
    "        a = bbepIT8951FlipByte(pState->mode, *s);\n"
    "        *s++ = bbepIT8951FlipByte(pState->mode, *e);\n"
    "        *e-- = a;\n"
    "    }\n"
    "    if (s == e) *s = bbepIT8951FlipByte(pState->mode, *s);\n"
    "}\n"
    "#endif // FASTEPD_IT8951_ROTATE_180\n"
    "\n" + FLIP_HELPER_ORIGINAL
)

FLIP_CALL_MARKER = "/* trmnl: it8951 rotate 180 */"
FLIP_CALL_ORIGINAL = (
    "    if (pState->iPanelType == BB_PANEL_IT8951) { // special case\n"
    "        if (pState->mode == BB_MODE_4BPP) {\n"
    "            it8951WriteFramebuffer4Bit(pState);\n"
    "        } else if (pState->mode == BB_MODE_2BPP) {\n"
    "            it8951WriteFramebuffer2Bit(pState);\n"
    "        } else {\n"
    "            it8951WriteFramebuffer1Bit(pState, false, 0, pState->native_height-1);\n"
    "        }\n"
)
FLIP_CALL_PATCHED = (
    "    if (pState->iPanelType == BB_PANEL_IT8951) { // special case\n"
    "#ifdef FASTEPD_IT8951_ROTATE_180\n"
    "        bbepIT8951Flip180(pState); " + FLIP_CALL_MARKER + "\n"
    "#endif\n"
    "        if (pState->mode == BB_MODE_4BPP) {\n"
    "            it8951WriteFramebuffer4Bit(pState);\n"
    "        } else if (pState->mode == BB_MODE_2BPP) {\n"
    "            it8951WriteFramebuffer2Bit(pState);\n"
    "        } else {\n"
    "            it8951WriteFramebuffer1Bit(pState, false, 0, pState->native_height-1);\n"
    "        }\n"
    "#ifdef FASTEPD_IT8951_ROTATE_180\n"
    "        bbepIT8951Flip180(pState); // back to the orientation the renderers draw in\n"
    "#endif\n"
)

PATCHES = [
    ("row-sized IT8951 pTemp", PTEMP_MARKER, PTEMP_ORIGINAL, PTEMP_PATCHED),
    ("IT8951 180-degree flip helper", FLIP_HELPER_MARKER, FLIP_HELPER_ORIGINAL, FLIP_HELPER_PATCHED),
    ("IT8951 180-degree flip in bbepFullUpdate", FLIP_CALL_MARKER, FLIP_CALL_ORIGINAL, FLIP_CALL_PATCHED),
]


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
    changed = False
    for name, marker, original, patched in PATCHES:
        if marker in text:
            continue
        count = text.count(original)
        if count != 1:
            _fail(f"expected 1 match for the {name} patch in {source}, found {count}; FastEPD changed?")
        text = text.replace(original, patched)
        changed = True
        print(f"patch_fastepd_it8951: {name} in {source}")
    if changed:
        source.write_text(text, encoding="utf-8")


_CLEAN_TARGETS = {"clean", "cleanall", "fullclean"}
_targets = set(COMMAND_LINE_TARGETS)  # noqa: F821
# A clean-only run happens before PlatformIO installs lib_deps, and doesn't compile FastEPD anyway
if not (_targets and _targets <= _CLEAN_TARGETS):
    _patch(_find_fastepd_source())

# Android UIAutomator2 Fallback Implementation Plan

## Goal

Reimplement Android UI hierarchy collection on top of the latest `origin/main` codebase without cherry-picking old local diffs. The new strategy is:

1. HTTP JSON-RPC to a running Python uiautomator2 server.
2. Bundled Python `uiautomator2` helper.
3. Existing shell `adb exec-out uiautomator dump /dev/tty` fallback.

The implementation must preserve current `origin/main` behavior and types, including:

- `validatePackageName` and `validateLocale` imports.
- `MAX_BUFFER_SIZE = 1024 * 1024 * 8`.
- `collectElements` support for `resource-id`.
- `checkable === "true"` element inclusion.
- `longPress(x, y, duration)` signatures.
- Current package dependency versions.

## Branch And Planning Stage

- Ran `git fetch origin`.
- Created `feature/android-uiautomator2-fallback` from `origin/main`.
- Ran the plan stage through opencode with an Opus 4.7-backed agent path. The requested `engineer-planner-claude` is configured for `github-copilot/claude-opus-4.7`; opencode reported it as a subagent and executed through its Opus 4.7 default path.

## Files To Change

- `dump_ui.py`
- `package.json`
- `src/android.ts`
- `src/robot.ts`
- `src/server.ts`
- `src/ios.ts`
- `src/iphone-simulator.ts`
- `src/mobile-device.ts` (required because it implements `Robot`)
- `test/android.ts`
- `README.md`
- `docs/UIAUTOMATOR_IMPLEMENTATION.md`

Do not add unrelated docs such as `docs/UNCOMMITTED_CHANGES.md`.

## Implementation Tasks

1. Add root `dump_ui.py`.
   - CLI: `python3 dump_ui.py -d <deviceId> -o <outputFile>`.
   - Use `argparse`.
   - `import uiautomator2 as u2`.
   - `d = u2.connect(device)`.
   - Read `d.info` to validate connection.
   - Write `d.dump_hierarchy()` XML to the output path as UTF-8.
   - Let exceptions exit non-zero.

2. Update packaging.
   - Set `"files": ["lib", "dump_ui.py"]`.
   - Set build to `tsc && chmod +x lib/index.js && cp dump_ui.py lib/`.
   - Runtime helper lookup order:
     1. `path.join(__dirname, "..", "dump_ui.py")`
     2. `path.join(__dirname, "dump_ui.py")`

3. Harden Android XML parsing.
   - Make `UiAutomatorXmlNode.node` optional and `UiAutomatorXml.hierarchy.node` optional.
   - Accept child nodes as either a single object or an array.
   - `collectElements(undefined)` returns `[]`.
   - `getElementsOnScreen()` returns `[]` when `hierarchy.node` is missing.

4. Implement dump provider chain.
   - `getUiAutomatorDump()` tries HTTP, Python, then shell.
   - HTTP:
     - `adb forward tcp:0 tcp:9008`, parse local port.
     - POST `http://127.0.0.1:<localPort>/jsonrpc/0`.
     - JSON-RPC payload method `dumpWindowHierarchy`, params `[false, 50]`.
     - Headers: `Content-Type: application/json`, `Accept-Encoding: ""`, `Connection: close`.
     - Timeout: 10 seconds.
     - Return `result.result` XML string.
     - Always remove the adb forward in `finally`.
   - Python:
     - Check `python3 -c "import uiautomator2"` with 5s timeout.
     - Temp file under `os.tmpdir()` named `ui_dump_<timestamp>.xml`.
     - Spawn `python3 [scriptPath, "-d", deviceId, "-o", tempFile]`.
     - Capture stderr.
     - Kill on 30s timeout.
     - Read temp file and delete it.
     - Best-effort temp file deletion on failure.
   - Shell:
     - Preserve `adb exec-out uiautomator dump /dev/tty`.
     - Retry up to 10 times with 500ms delay.
     - Retry on null root, idle-state error, short `ERROR`, missing `<?xml`, and empty hierarchy for rotations 0/90/180/270.
     - Final error: `ActionableError("Failed to get UIAutomator XML after 10 tries")`.

5. Add `mobile_multi_tap_on_screen`.
   - `Robot.multiTap(coordinates: Array<{ x: number; y: number }>, delayMs: number): Promise<void>`.
   - Android, iOS, simulator, and `MobileDevice` loop through coordinates, tapping each point.
   - Delay only between taps.
   - Register the MCP tool with the current six-argument wrapper:
     `tool(name, title, description, schema, annotations, cb)`.

6. Document behavior.
   - README Requirements: ADB required, Python 3.7+ with `uiautomator2` optional but recommended, secure screens such as TransKey/banking/PIN may require Python fallback, install and verify commands.
   - `docs/UIAUTOMATOR_IMPLEMENTATION.md`: HTTP, Python, shell fallback, order, retry conditions, secure keypad rationale, packaging note.
   - Coordinate policy: UIAutomator `bounds` are absolute pixel rectangles in current orientation; `mobile_list_elements_on_screen.coordinates` remains a rectangle field for API compatibility; point tools receive point coordinates; element taps must use rect centers; secure/random keypads must refresh elements before tapping.

7. Validate.
   - `npm run lint`
   - `npm run build`
   - `npm test`
   - `npm pack --dry-run` and confirm `dump_ui.py` is included.
   - `python3 -c "import uiautomator2; print('ok')"`
   - `adb devices`
   - With MCP running against the Samsung Android device:
     - `mobile_list_available_devices`
     - `mobile_list_elements_on_screen(device=<Samsung device id>)`
     - Confirm general screens return elements.
     - Confirm secure keypad/mock TransKey screens return labels and coordinates for numeric keys, delete, close.
     - Confirm `mobile_multi_tap_on_screen` can repeat identical coordinates.

## Validation Stage

After implementation and local checks, run opencode validation through an Opus 4.7-backed verifier agent. The available `engineer-verifier-claude` agent is configured for `github-copilot/claude-opus-4.7`.

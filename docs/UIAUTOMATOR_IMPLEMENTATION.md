# Android UIAutomator Hierarchy Collection

Android hierarchy collection uses three providers in order. Each provider is attempted only long enough to determine whether it can return XML; failures fall through to the next provider.

## 1. HTTP JSON-RPC

The first provider talks to a running Python `uiautomator2` server on the device.

- The server port is forwarded with `adb forward tcp:0 tcp:9008`.
- Mobile MCP posts to `http://127.0.0.1:<localPort>/jsonrpc/0`.
- The JSON-RPC method is `dumpWindowHierarchy` with params `[false, 50]`.
- The request uses `Content-Type: application/json`, disables `Accept-Encoding`, and closes the connection.
- The request timeout is 10 seconds.
- The adb forward is always removed in `finally`.

This provider is fastest when the device already has the uiautomator2 server available. If the server is not running or not installed, that failure is expected and the Python helper is tried next.

## 2. Python uiautomator2 Helper

The second provider runs the bundled helper:

```bash
python3 dump_ui.py -d <deviceId> -o <outputFile>
```

Before invoking the helper, Mobile MCP checks:

```bash
python3 -c "import uiautomator2"
```

The helper connects with `u2.connect(device)`, reads `d.info` to validate the connection, dumps `d.dump_hierarchy()`, and writes UTF-8 XML to the output file. Temporary files are created under `os.tmpdir()` and are deleted after reading, including best-effort cleanup on failure. The helper has a 30 second timeout.

## 3. Shell Fallback

The final provider preserves the existing shell behavior:

```bash
adb exec-out uiautomator dump /dev/tty
```

It retries up to 10 times with a 500ms delay. Retry conditions are:

- `null root node returned by UiTestAutomationBridge`
- `ERROR: could not get idle state`
- short `ERROR` output
- output without `<?xml`
- empty `<hierarchy rotation="0" />`, `90`, `180`, or `270`

If all attempts fail, Mobile MCP raises:

```text
Failed to get UIAutomator XML after 10 tries
```

## XML Shape Handling

Some devices return a single root node, some return an array, and empty or protected surfaces can return a hierarchy without nodes. The Android parser accepts all of these shapes. Missing nodes produce an empty element list instead of a runtime error.

Collected elements include nodes with text, content description, hint, `resource-id`, or `checkable="true"`. Bounds parsing is defensive; nodes with missing bounds, unparsable bounds, `width <= 0`, or `height <= 0` are ignored.

## Coordinate Policy

Android rectangles are derived directly from UIAutomator XML `bounds="[left,top][right,bottom]"` values:

- `ScreenElement.rect.x` is `left`
- `ScreenElement.rect.y` is `top`
- `ScreenElement.rect.width` is `right - left`
- `ScreenElement.rect.height` is `bottom - top`

All values are absolute pixel coordinates in the Android device's current screen orientation. Mobile MCP does not convert these values to dp, density-independent pixels, normalized coordinates, or screenshot-scaled coordinates. Orientation normalization is not applied.

The MCP `mobile_list_elements_on_screen` response keeps the existing field name `coordinates` for API compatibility, but that object is a rectangle, not a tap point. Using `coordinates.x` and `coordinates.y` directly taps the top-left corner. Element-based taps should use the rectangle center:

```ts
const centerX = element.coordinates.x + Math.floor(element.coordinates.width / 2);
const centerY = element.coordinates.y + Math.floor(element.coordinates.height / 2);
```

Point tools accept point coordinates:

- `mobile_click_on_screen_at_coordinates`
- `mobile_double_tap_on_screen`
- `mobile_long_press_on_screen_at_coordinates`
- `mobile_multi_tap_on_screen`

The safe element flow is: list elements, find the target by text/label/identifier, compute the rectangle center, then pass that point to the tap tool. Secure and randomized keypads should always refresh the element list immediately before tapping because key layouts can change. `mobile_multi_tap_on_screen` taps its point array in order, allows repeated identical points, waits `delayMs` only between taps, and does not wait after the final tap.

## Secure Keypads And TransKey

Secure PIN and banking keypads often race or hide parts of the hierarchy from the platform shell `uiautomator` command. The HTTP and Python uiautomator2 paths use the uiautomator2 automation bridge, which has proven more reliable for TransKey-style mock keypads and can expose numeric buttons, delete, close, and their coordinates when shell-only dumps return empty or transient error output.

## Package Distribution

`dump_ui.py` must be included in the npm package. The package includes both:

- root `dump_ui.py`
- copied `lib/dump_ui.py` after `npm run build`

At runtime Mobile MCP searches:

1. `path.join(__dirname, "..", "dump_ui.py")`
2. `path.join(__dirname, "dump_ui.py")`

This covers ts-node development, built execution, and installed npm package layouts.

# Patch map

The upstream APK already contains notification glass code, but its normal install path only wires Quick Settings hooks.

## Notification-only v0.3

The tested notification flavor changes three things:

1. `lambda$install$0` calls `hookNotifications()`.
2. `lambda$install$1` calls `hookNotificationText()`.
3. Quick Settings lambdas are no-ops, while `lambda$install$7` keeps `hookShadeVisibility()`.

For grouped notifications, two upstream predicates are forced to `false`:

```java
private static boolean isExpandedGroupSummary(View view) {
    return false;
}

private static boolean isChildOfCollapsedNotificationGroup(View view) {
    return false;
}
```

This is the change that fixed grouped rows on the tested One UI build. The previous behavior suppressed the child `NotificationBackgroundView` surfaces which Samsung uses to compose the grouped card.

## Unified v1.0

The unified flavor does **not** replace any Quick Settings hook. `SystemUiLiquidGlass.install(classLoader)` runs unchanged. Immediately afterwards, the module entrypoint also invokes:

```java
SystemUiLiquidGlass.hookNotifications(classLoader);
SystemUiLiquidGlass.hookNotificationText(classLoader);
```

The existing `handleLoadPackage` catch region is compacted so both added calls are covered by the same catch-all. The two grouped-notification predicates are patched exactly as in notification-only v0.3.

The patcher operates on method names and DEX class metadata rather than relying on a single hard-coded file offset. It still intentionally validates expected method shapes and will abort on an incompatible upstream build instead of blindly corrupting a DEX.

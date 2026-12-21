package com.maxrave.simpmusic.expect

// In-app updating exists on Android only; elsewhere the button opens the release page.
actual suspend fun downloadUpdate(
    tagName: String,
    onProgress: (Float?) -> Unit,
): String? {
    openUrl("https://github.com/__PATCH_REPO__/releases/latest")
    return null
}

actual fun installDownloadedUpdate(path: String) = Unit

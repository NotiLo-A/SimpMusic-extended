package com.maxrave.simpmusic.expect

/**
 * Downloads the build of release [tagName] that fits this device from the GitHub releases and returns
 * the saved file's path. [onProgress] gets 0..1, or null while the size is unknown.
 *
 * Implemented only on Android; other platforms open the download page in the browser and return null.
 * Throws when the download fails.
 */
expect suspend fun downloadUpdate(
    tagName: String,
    onProgress: (Float?) -> Unit,
): String?

/** Starts installing the APK file [downloadUpdate] returned (Android only; no-op elsewhere). */
expect fun installDownloadedUpdate(path: String)

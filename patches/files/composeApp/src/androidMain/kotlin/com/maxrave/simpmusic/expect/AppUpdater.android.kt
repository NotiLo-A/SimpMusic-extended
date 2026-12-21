package com.maxrave.simpmusic.expect

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import androidx.core.net.toUri
import com.maxrave.logger.Logger
import com.maxrave.simpmusic.BuildKonfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import multiplatform.network.cmptoast.ToastGravity
import multiplatform.network.cmptoast.showToast
import org.koin.mp.KoinPlatform.getKoin
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

private const val TAG = "AppUpdater"
private const val RELEASES_API = "https://api.github.com/repos/__PATCH_REPO__/releases/tags/"

private fun open(
    url: String,
    accept: String? = null,
): HttpURLConnection =
    (URL(url).openConnection() as HttpURLConnection).apply {
        instanceFollowRedirects = true
        connectTimeout = 15_000
        readTimeout = 30_000
        setRequestProperty("User-Agent", "SimpMusic")
        accept?.let { setRequestProperty("Accept", it) }
    }

/** SimpMusic-extended-<flavor>-<abi>-release.apk for this device, or the universal build when the ABI has none. */
private fun pickApk(
    names: Map<String, String>,
    packageName: String,
): Pair<String, String> {
    if (packageName == "com.spotify.music") {
        names["SimpMusic-extended-full-vivo-release.apk"]?.let { return "SimpMusic-extended-full-vivo-release.apk" to it }
        names["SimpMusic-full-vivo-release.apk"]?.let { return "SimpMusic-full-vivo-release.apk" to it }
    }
    val flavor = BuildKonfig.flavor
    val candidates =
        Build.SUPPORTED_ABIS.map { "SimpMusic-extended-$flavor-$it-release.apk" } +
            "SimpMusic-extended-$flavor-universal-release.apk" +
            Build.SUPPORTED_ABIS.map { "SimpMusic-$flavor-$it-release.apk" } +
            "SimpMusic-$flavor-universal-release.apk"
    for (name in candidates) names[name]?.let { return name to it }
    error("No $flavor APK in this release")
}

actual suspend fun downloadUpdate(
    tagName: String,
    onProgress: (Float?) -> Unit,
): String? =
    withContext(Dispatchers.IO) {
        val context: AppCompatActivity = getKoin().get()
        val tags = listOf(tagName, if (tagName.startsWith("v")) tagName.drop(1) else "v$tagName").distinct()
        var body: String? = null
        for (tag in tags) {
            val conn = open(RELEASES_API + tag, "application/vnd.github+json")
            try {
                if (conn.responseCode == 200) {
                    body = conn.inputStream.bufferedReader().use { it.readText() }
                    break
                }
            } finally {
                conn.disconnect()
            }
        }
        val release = Json.parseToJsonElement(body ?: error("Release $tagName was not found on GitHub")).jsonObject
        val assets =
            release["assets"]!!.jsonArray.associate {
                val o = it.jsonObject
                o["name"]!!.jsonPrimitive.content to o["browser_download_url"]!!.jsonPrimitive.content
            }
        val (name, url) = pickApk(assets, context.packageName)
        Logger.i(TAG, "Downloading $name")

        val dir = File(context.cacheDir, "updates").apply { deleteRecursively(); mkdirs() }
        val part = File(dir, "$name.part")
        val target = File(dir, name)
        val conn = open(url)
        try {
            check(conn.responseCode == 200) { "Download failed: HTTP ${conn.responseCode}" }
            val total = conn.contentLengthLong
            conn.inputStream.use { input ->
                part.outputStream().use { output ->
                    val buffer = ByteArray(64 * 1024)
                    var done = 0L
                    var last = -1
                    while (true) {
                        coroutineContext.ensureActive()
                        val n = input.read(buffer)
                        if (n < 0) break
                        output.write(buffer, 0, n)
                        done += n
                        if (total > 0) {
                            val percent = (done * 100 / total).toInt()
                            if (percent != last) {
                                last = percent
                                withContext(Dispatchers.Main) { onProgress(done.toFloat() / total) }
                            }
                        }
                    }
                }
            }
            if (!part.renameTo(target)) error("Could not save $name")
        } catch (e: Throwable) {
            part.delete()
            throw e
        } finally {
            conn.disconnect()
        }
        target.absolutePath
    }

actual fun installDownloadedUpdate(path: String) {
    val context: AppCompatActivity = getKoin().get()
    // Installing from the app needs the user's one-time "install unknown apps" approval.
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !context.packageManager.canRequestPackageInstalls()) {
        context.startActivity(
            Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, "package:${context.packageName}".toUri())
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        )
        return
    }
    runCatching {
        val uri: Uri = FileProvider.getUriForFile(context, "${context.packageName}.FileProvider", File(path))
        context.startActivity(
            Intent(Intent.ACTION_VIEW)
                .setDataAndType(uri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK),
        )
    }.onFailure {
        Logger.e(TAG, "Install failed: ${it.message}")
        showToast("Could not start update: ${it.message}", ToastGravity.Bottom)
    }
}

package com.studylock.companion

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.widget.*
import org.jsoup.Jsoup
import java.net.URI
import java.util.concurrent.Executors
import javax.net.ssl.HttpsURLConnection

/** Only fetch explicit HTTPS pages. No scripts, embedded resources or external intents. */
class StudyReader : Activity() {
    private val worker = Executors.newSingleThreadExecutor()
    private lateinit var body: LinearLayout
    private lateinit var sites: Set<String>
    private lateinit var blocked: Set<String>
    private var family = false
    private var exact = false
    private var session: String? = null
    private fun permits(uri: URI) = !(focusPrefs().getBoolean("block_feeds", false) && PhonePolicy.isFeed(uri)) && StudyRules.permits(uri, sites, blocked, exact)
    private val history = mutableListOf<URI>()
    private var generation = 0

    private fun active() = session == focusPrefs().getString("session_id", null) && focusPrefs().getBoolean("monitoring_active", false) &&
        focusPrefs().getString("focus_mode", "") == StudyRules.LIST

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        sites = focusPrefs().getStringSet("focus_sites", emptySet()).orEmpty().toSet()
        blocked = focusPrefs().getStringSet("blocked_pages", emptySet()).orEmpty().toSet()
        family = focusPrefs().getBoolean("family_filter", false)
        exact = focusPrefs().getBoolean("exact_pages", false)
        session = focusPrefs().getString("session_id", null)
        val pad = (20 * resources.displayMetrics.density).toInt()
        body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad * 2, pad, pad * 2)
        }
        setContentView(ScrollView(this).apply {
            setBackgroundColor(Color.rgb(10, 16, 13))
            addView(body)
        })
        val uri = StudyRules.bookmark(intent.getStringExtra("site").orEmpty())
        if (uri == null || !active() || !permits(uri)) finish() else open(uri)
    }

    override fun onPause() {
        CompanionService.onStudyPause(this)
        super.onPause()
    }

    override fun onResume() {
        super.onResume()
        CompanionService.onStudyResume(this)
        if (!active()) finish()
    }

    private fun line(value: String, size: Float) {
        body.addView(TextView(this).apply {
            text = value
            textSize = size
            setTextColor(Color.rgb(226, 237, 225))
            setPadding(0, 20, 0, 20)
        })
    }

    private fun button(title: String, action: () -> Unit) {
        body.addView(Button(this).apply {
            text = title
            isAllCaps = false
            setOnClickListener { action() }
        })
    }

    private fun fetch(start: URI): Pair<URI, org.jsoup.nodes.Document> {
        var target = start
        val checked = mutableSetOf<String>()
        repeat(6) {
            require(permits(target) && active())
            if (family && checked.add(target.host.lowercase())) {
                FamilyFilter.check(target.host)
                require(active())
            }
            val conn = target.toURL().openConnection() as HttpsURLConnection
            try {
                conn.instanceFollowRedirects = false
                conn.connectTimeout = 5000
                conn.readTimeout = 7000
                conn.useCaches = false
                when (conn.responseCode) {
                    301, 302, 303, 307, 308 -> target = target.resolve(requireNotNull(conn.getHeaderField("Location")))
                    200 -> {
                        require(conn.contentType?.substringBefore(';')?.trim()?.equals("text/html", true) == true)
                        require(conn.contentLengthLong <= 3_000_000)
                        val bytes = conn.inputStream.use { input ->
                            val buffer = object : java.io.ByteArrayOutputStream() {
                                fun stream() = java.io.ByteArrayInputStream(buf, 0, count)
                            }
                            val chunk = ByteArray(8192)
                            while (true) {
                                val n = input.read(chunk)
                                if (n < 0) break
                                require(buffer.size() + n <= 3_000_000)
                                buffer.write(chunk, 0, n)
                            }
                            buffer.stream()
                        }
                        return target to Jsoup.parse(bytes, null, target.toString())
                    }
                    else -> error("Page unavailable")
                }
            } finally { conn.disconnect() }
        }
        error("Too many redirects")
    }

    private fun open(uri: URI) {
        if (!active() || !permits(uri)) return
        val current = ++generation
        if (history.size >= 30) history.removeAt(0)
        history.add(uri)
        body.removeAllViews()
        button("Back to StudyLock") { finish() }
        if (history.size > 1) button("Previous page") {
            history.removeAt(history.lastIndex)
            open(history.removeAt(history.lastIndex))
        }
        (body.parent as ScrollView).scrollTo(0, 0)
        line("Reading · " + uri.host, 14f)
        worker.execute {
            val result = runCatching {
                val (url, doc) = fetch(uri)
                val root = doc.selectFirst("article, main") ?: doc.body()
                root.select("nav, aside, script, style, footer, form").remove()
                val paragraphs = root.select("h1,h2,h3,p,li,pre").asSequence()
                    .map { it.text() }.filter { it.isNotBlank() }.take(500).joinToString("\n\n")
                val links = root.select("a[href]").asSequence().mapNotNull { link ->
                    val dest = runCatching { url.resolve(link.attr("href")) }.getOrNull()
                    if (dest == null || !permits(dest) || link.text().isBlank()) null
                    else link.text().take(75) to dest
                }.distinctBy { it.second }.take(25).toList()
                Triple(doc.title(), paragraphs.ifBlank { root.text() }.take(100000), links)
            }
            runOnUiThread {
                if (current != generation || isDestroyed || isFinishing) return@runOnUiThread
                if (!active()) { finish(); return@runOnUiThread }
                result.onSuccess { (title, content, links) ->
                    line(title, 23f)
                    line(content.ifBlank { "No readable text. Try a static article." }, 17f)
                    if (links.isNotEmpty()) line("More on approved sites", 15f)
                    links.forEach { (caption, dest) -> button(caption + " · " + dest.host) { open(dest) } }
                }.onFailure {
                    if (it is FamilyFilter.Denied) line("Family filter blocked this domain or could not verify it. Check your connection and try again.", 16f)
                    else line("Page unavailable. Check the exact HTTPS host, redirects, connection and page size. Interactive sites need a browser.", 16f) }
            }
        }
    }

    override fun onDestroy() {
        generation++
        worker.shutdownNow()
        super.onDestroy()
    }
}

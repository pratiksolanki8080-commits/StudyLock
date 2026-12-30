package com.studylock.companion

import android.Manifest
import android.app.Activity
import android.app.AppOpsManager
import android.app.admin.DevicePolicyManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Process
import android.os.PowerManager
import android.provider.Settings
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ImageView
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    private lateinit var familySwitch: android.widget.Switch
    private lateinit var pairingCard: LinearLayout
    private lateinit var pairingOptions: LinearLayout
    private lateinit var urlInput: EditText
    private lateinit var statusLine: TextView
    private var startButton: Button? = null
    private lateinit var tools: LinearLayout
    private var clockView: TextView? = null
    private val timerTick = object : Runnable {
        override fun run() {
            val label = clockView ?: return
            if (!focusPrefs().getBoolean("monitoring_active", false) || expireOfflineSession()) return
            val clock = focusPrefs().clock()
            val now = android.os.SystemClock.elapsedRealtime()
            val online = clock.online(now)
            val sec = (clock.remaining(now) + 999) / 1000
            val time = String.format(java.util.Locale.ROOT, "%02d:%02d:%02d",
                sec / 3600, (sec / 60) % 60, sec % 60)
            val title = when {
                CompanionService.running == null -> "Local timer · monitoring service unavailable"
                clock.contact < 0 && focusPrefs().getString("session_url", "").isNullOrBlank() -> "Independent phone timer"
                !online -> "PC offline · reconnecting automatically"
                else -> "PC connected · phone timer"
            }
            label.text = "$title\n$time"
            label.setTextColor(if (online) sage else gold)
            tools.postDelayed(this, 1000L)
        }
    }
    private var networkConsent: (() -> Unit)? = null
    private var pendingStart = false
    private var pendingPhoneOnly = false
    private var checking = false
    private var endReceiverRegistered = false
    private val sessionEndedReceiver = object : android.content.BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            // Only the service can mark the paired session complete.
            if (focusPrefs().getBoolean("monitoring_active", false)) return
            tools.postDelayed({ if (!isDestroyed) refreshStatus() }, 1200L)
            runCatching { stopLockTask() }
            if (::statusLine.isInitialized) {
                statusLine.text = "Focus session completed · phone monitoring stopped"
                statusLine.setTextColor(sage)
            }
            startButton?.isEnabled = true
            refreshStatus()
        }
    }
    private val bg = Color.rgb(10, 16, 13)
    private val cardColor = Color.rgb(18, 29, 23)
    private val textColor = Color.rgb(242, 240, 233)
    private val muted = Color.rgb(161, 173, 163)
    private val sage = Color.rgb(167, 197, 165)
    private val gold = Color.rgb(224, 176, 92)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = bg
        window.navigationBarColor = bg
        val endFilter = android.content.IntentFilter(CompanionService.ACTION_SESSION_ENDED)
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(sessionEndedReceiver, endFilter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(sessionEndedReceiver, endFilter)
        }
        endReceiverRegistered = true
        handlePairIntent(intent)
        render()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (focusPrefs().getBoolean("monitoring_active", false)) return
        setIntent(intent)
        handlePairIntent(intent)
        if (::urlInput.isInitialized && intent.data?.host == "pair") {
            urlInput.setText(focusPrefs().getString("session_url", ""))
            pairingOptions.visibility = android.view.View.VISIBLE
        }
    }

    override fun onPause() {
        CompanionService.onStudyPause(this)
        super.onPause()
    }

    override fun onResume() {
        super.onResume()
        CompanionService.onStudyResume(this)
        refreshStatus()
        val prefs = getSharedPreferences("studylock", MODE_PRIVATE)
        if (prefs.getBoolean("monitoring_active", false) &&
            prefs.getString("focus_mode", "") == StudyRules.PIN &&
            !prefs.getBoolean("pin_request_attempted", false)
        ) {
            requestScreenPinning()
        }
    }

    override fun onStart() {
        super.onStart()
        val prefs = focusPrefs()
        if (!guardRequested() && adminEnabled()) releaseAdmin()
        if (prefs.getBoolean("monitoring_active", false)) {
            if (prefs.clock().expired(android.os.SystemClock.elapsedRealtime(), bootCounter())) {
                finishPhoneSession()
            } else if (CompanionService.running == null) {
                runCatching { startForegroundService(Intent(this, CompanionService::class.java)) }
                    .onFailure { Toast.makeText(this, "Monitoring unavailable. Check Android permissions.", Toast.LENGTH_LONG).show() }
            }
        }
        refreshStatus()
    }


    override fun onStop() {
        tools.removeCallbacks(timerTick)
        super.onStop()
    }

    private fun handlePairIntent(source: Intent?) {
        if (focusPrefs().getBoolean("monitoring_active", false)) return
        val uri = source?.data ?: return
        if (uri.scheme == "studylock" && uri.host == "pair") {
            val pairedUrl = uri.getQueryParameter("url")
            if (!pairedUrl.isNullOrBlank()) getSharedPreferences("studylock", MODE_PRIVATE).edit().putString("session_url", pairedUrl).apply()
        }
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun rounded(color: Int, radius: Int = 18): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(radius).toFloat() }

    private fun label(value: String, size: Float, color: Int, bold: Boolean = false): TextView =
        TextView(this).apply {
            text = value
            textSize = size
            setTextColor(color)
            typeface = if (bold) Typeface.create("sans-serif", Typeface.BOLD) else Typeface.create("sans-serif", Typeface.NORMAL)
        }

    private fun card(parent: LinearLayout, title: String, description: String? = null): LinearLayout {
        val shell = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = rounded(cardColor)
            setPadding(dp(18), dp(17), dp(18), dp(17))
        }
        parent.addView(shell, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { bottomMargin = dp(12) })
        shell.addView(label(title, 15f, textColor, true))
        if (description != null) shell.addView(label(description, 12f, muted).apply { setPadding(0, dp(5), 0, dp(10)) })
        return shell
    }

    private fun actionButton(caption: String, color: Int, onClick: () -> Unit): Button =
        Button(this).apply {
            text = caption
            isAllCaps = false
            textSize = 13f
            setTextColor(if (color == sage) Color.rgb(10, 20, 13) else textColor)
            background = rounded(color, 12)
            setPadding(dp(14), dp(9), dp(14), dp(9))
            setOnClickListener { onClick() }
        }

    private fun render() {
        val scroll = ScrollView(this).apply { setBackgroundColor(bg) }
        val body = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(20), dp(24), dp(20), dp(30)) }
        scroll.addView(body)
        setContentView(scroll)
        val brandRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = android.view.Gravity.CENTER_VERTICAL
        }
        val fullLogo = runCatching {
            assets.open("studylock-logo.webp").use { BitmapFactory.decodeStream(it) }
        }.getOrNull()
        if (fullLogo != null) {
            val logoView = ImageView(this).apply {
                setImageBitmap(fullLogo)
                scaleType = ImageView.ScaleType.FIT_CENTER
                adjustViewBounds = true
                contentDescription = "Full StudyLock logo"
            }
            brandRow.addView(
                logoView,
                LinearLayout.LayoutParams(dp(84), dp(104)).apply { rightMargin = dp(15) }
            )
        }
        val brandText = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        brandText.addView(label("STUDYLOCK", 18f, textColor, true))
        brandText.addView(label("FOCUS TIMER", 9f, gold, true).apply {
            setPadding(0, dp(3), 0, 0)
        })
        brandRow.addView(brandText, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        body.addView(brandRow)
        tools = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        body.addView(tools)
        val connection = card(body, "Study on this phone", "No QR or Wi-Fi needed. Use Study list for allowed apps and websites, or Pin for one screen.")
        pairingCard = connection
        connection.addView(actionButton("Start without PC", sage) {
            startMonitoring(phoneOnly = true)
        }, LinearLayout.LayoutParams(-1, dp(50)))
        connection.addView(actionButton("Pair with Windows · optional", Color.rgb(39, 58, 44)) {
            pairingOptions.visibility = if (pairingOptions.isShown) android.view.View.GONE else android.view.View.VISIBLE
        }, LinearLayout.LayoutParams(-1, dp(48)).apply { topMargin = dp(8) })
        pairingOptions = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = if (intent.data?.host == "pair") android.view.View.VISIBLE else android.view.View.GONE
        }
        connection.addView(pairingOptions)
        pairingOptions.addView(label("Scan the PC code with your camera or paste its link.", 13f, muted))
        urlInput = EditText(this).apply {
            setSingleLine(true); textSize = 12f; setTextColor(textColor); setHintTextColor(muted)
            hint = "http://192.168.x.x:17891/?t=..."
            setPadding(dp(12), dp(12), dp(12), dp(12)); background = rounded(bg, 10)
            setText(getSharedPreferences("studylock", MODE_PRIVATE).getString("session_url", "") ?: "")
        }
        pairingOptions.addView(urlInput, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)))
        startButton = actionButton("Start phone monitoring", sage) { startMonitoring() }
        pairingOptions.addView(startButton, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(50)).apply { topMargin = dp(12) })

        val notes = card(body, "Parking Lot", "Keep a thought for later. Saved only on this phone.")
        notes.addView(actionButton("Open local notes", Color.rgb(39, 58, 44)) { localNotes() })

        val filters = card(body, "Adult site filter", "In Study Reader, Cloudflare Families checks domain names. Unknown sites stay closed.")
        familySwitch = android.widget.Switch(this).apply {
            text = "Block in Study Reader"
            textSize = 16f
            minHeight = dp(48)
            setTextColor(textColor)
            setOnCheckedChangeListener { _, checked ->
                if (!focusPrefs().getBoolean("monitoring_active", false)) {
                    focusPrefs().edit().putBoolean("family_filter", checked).apply()
                }
            }
        }
        filters.addView(familySwitch)
        if (Build.VERSION.SDK_INT >= 28) {
            filters.addView(actionButton("Set up for the whole phone  →", Color.rgb(39, 58, 44)) {
                familyDnsSetup()
            }, LinearLayout.LayoutParams(-1, -2))
        }

        val access = card(body, "Permissions", "Usage Access detects app switching. Notifications show when monitoring is active. Battery optimisation can delay or stop background work on some phones.")
        access.addView(actionButton("Open Usage Access settings", Color.rgb(39, 58, 44)) {
            startActivity(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS))
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)).apply { topMargin = dp(6) })
        if (Build.VERSION.SDK_INT >= 33) {
            access.addView(actionButton("Allow notifications", Color.rgb(39, 58, 44)) {
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 31)
            }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)).apply { topMargin = dp(8) })
        }
        access.addView(actionButton("Open battery optimisation settings", Color.rgb(39, 58, 44)) {
            runCatching { startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)) }
                .onFailure { Toast.makeText(this, "Open Android Settings → Apps → StudyLock → Battery and choose Unrestricted.", Toast.LENGTH_LONG).show() }
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)).apply { topMargin = dp(8) })
        access.addView(label("For best reliability, find StudyLock in the battery list and select Unrestricted / Don't optimise. Android and some manufacturers can still apply limits.", 10f, muted).apply { setPadding(0, dp(6), 0, 0) })

        val modes = card(body, "Choose how to focus")
        for ((name, detail) in listOf(
            "✓   Study list" to "Use essentials and selected apps. Filter short videos and reading sites.",
            "▣   Pin screen" to "Stay in StudyLock. Confirm Android’s pin request.",
            "◷   Alerts only" to "Keep reminders without blocking apps."
        )) {
            modes.addView(label(name, 15f, sage, true).apply { setPadding(0, dp(13), 0, dp(3)) })
            modes.addView(label(detail, 13f, muted))
        }
        statusLine = label("Not connected yet.", 12f, sage, true)
        statusLine.setPadding(0, dp(8), 0, dp(14))
        body.addView(statusLine)
        body.addView(label("If the PC disconnects, the phone keeps its own timer. Use the session password to end early. Only Pin mode asks for screen pinning. On a personal phone, Android may show its own confirmation and the owner can still leave pinning or revoke permissions in system settings. Strong kiosk mode requires explicit device-owner provisioning.", 10f, gold).apply { setPadding(0, dp(18), 0, 0) })
    }

    private fun localNotes() {
        val field = EditText(this).apply {
            hint = "Write a thought for later"
            filters = arrayOf(android.text.InputFilter.LengthFilter(4000))
            setText(focusPrefs().getString("local_notes", ""))
            minLines = 3
            maxLines = 8
        }
        android.app.AlertDialog.Builder(this).setTitle("Parking Lot · this phone")
            .setView(field).setNegativeButton("Cancel", null)
            .setPositiveButton("Save") { _, _ ->
                focusPrefs().edit().putString("local_notes", field.text.toString()).apply()
            }.show()
    }

    private fun hasUsageAccess(): Boolean {
        val appOps = getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
        return appOps.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), packageName) == AppOpsManager.MODE_ALLOWED
    }

    private fun isBatteryOptimisationDisabled(): Boolean {
        val power = getSystemService(Context.POWER_SERVICE) as PowerManager
        return power.isIgnoringBatteryOptimizations(packageName)
    }

    private fun isStrictLockTaskAllowed(): Boolean {
        val policy = getSystemService(Context.DEVICE_POLICY_SERVICE) as DevicePolicyManager
        return policy.isLockTaskPermitted(packageName)
    }

    private fun refreshStatus() {
        if (!::statusLine.isInitialized) return
        val permissions = mutableListOf<String>()
        if (!hasUsageAccess()) permissions.add("App-switch alerts need Usage Access")
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) permissions.add("notifications off")
        if (!isBatteryOptimisationDisabled()) permissions.add("battery optimisation active")
        val prefs = getSharedPreferences("studylock", MODE_PRIVATE)
        val monitoring = prefs.getBoolean("monitoring_active", false)
        familySwitch.isEnabled = !monitoring
        familySwitch.isChecked = prefs.getBoolean("family_filter", false)
        pairingCard.visibility = if (monitoring) android.view.View.GONE else android.view.View.VISIBLE
        showTools(monitoring)
        urlInput.isEnabled = !monitoring
        startButton?.isEnabled = !monitoring && !checking
        startButton?.text = if (monitoring) "Monitoring active" else "Choose apps or pin screen"
        val prefix = if (monitoring) "Monitoring active" else if (permissions.isEmpty()) "Ready" else "Needs attention"
        val pinInfo = if (pinned()) "Screen pinned" else "Screen unpinned"
        val permissionText = permissions.joinToString(" · ").ifEmpty { "permissions ready" }
        statusLine.text = prefix + " · " + permissionText + " · " + pinInfo
        statusLine.setTextColor(if (permissions.isEmpty()) sage else gold)
    }

    private fun requestScreenPinning() {
        val prefs = getSharedPreferences("studylock", MODE_PRIVATE)
        if (prefs.getBoolean("pin_request_attempted", false)) return
        prefs.edit().putBoolean("pin_request_attempted", true).apply()
        runCatching { startLockTask() }
            .onSuccess {
                val message = if (isStrictLockTaskAllowed()) {
                    "StudyLock entered managed lock-task mode."
                } else {
                    "Confirm Android's screen-pinning prompt if it appears."
                }
                Toast.makeText(this, message, Toast.LENGTH_LONG).show()
            }
            .onFailure {
                Toast.makeText(this, "Monitoring is active, but screen pinning is unavailable on this device.", Toast.LENGTH_LONG).show()
            }
    }

    private fun startMonitoring(phoneOnly: Boolean = false) {
        if (checking || focusPrefs().getBoolean("monitoring_active", false)) return
        val url = urlInput.text.toString().trim()
        val uri = runCatching { Uri.parse(url) }.getOrNull()
        if (!phoneOnly && (uri == null || uri.scheme != "http" || uri.host.isNullOrBlank() || uri.getQueryParameter("t").isNullOrBlank())) {
            Toast.makeText(this, "Scan the desktop QR code first, or paste its full local URL.", Toast.LENGTH_LONG).show()
            return
        }
        if (!phoneOnly) focusPrefs().edit().putString("session_url", url).apply()
        if (!phoneOnly && !hasUsageAccess()) {
            Toast.makeText(this, "Grant Usage Access, then return and tap Start again.", Toast.LENGTH_LONG).show()
            startActivity(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS))
            return
        }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            pendingStart = true
            pendingPhoneOnly = phoneOnly
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 31)
            return
        }
        if (phoneOnly) {
            chooseSession(null, phoneOnly = true) { verifier -> beginSession("", verifier, null) }
            return
        }
        if (uri == null) return
        checking = true
        startButton?.isEnabled = false
        startButton?.text = "Checking PC connection…"
        val endpoint = uri.buildUpon().encodedPath("/api/state").clearQuery()
            .appendQueryParameter("t", uri.getQueryParameter("t")).fragment(null).build().toString()
        kotlin.concurrent.thread(name = "PairCheck") {
            var suggestion: OfflineClock? = null
            val result = checkPairing(endpoint) { suggestion = it }
            runOnUiThread {
                checking = false
                if (isDestroyed || isFinishing) return@runOnUiThread
                refreshStatus()
                fun current() = !focusPrefs().getBoolean("monitoring_active", false) &&
                    urlInput.text.toString().trim() == url
                fun proceed() {
                    if (current()) chooseSession(suggestion) { verifier -> if (current()) beginSession(url, verifier, suggestion) }
                }
                if (!hasWindowFocus() || !current()) return@runOnUiThread
                when (result) {
                    PairCheck.READY -> proceed()
                    PairCheck.UNREACHABLE -> android.app.AlertDialog.Builder(this)
                        .setTitle("PC unreachable")
                        .setMessage("Check Wi-Fi and refresh the PC QR code. If you continue offline, the phone keeps your chosen timer even if Windows reconnects.")
                        .setNegativeButton("Go back", null)
                        .setPositiveButton("Choose offline session") { _, _ -> proceed() }.show()
                    else -> {
                        focusPrefs().edit().remove("session_url").apply()
                        urlInput.text.clear()
                        android.app.AlertDialog.Builder(this)
                            .setTitle(if (result == PairCheck.EXPIRED) "Session expired" else "Invalid PC response")
                            .setMessage("Monitoring has not started. In Windows, open Phone QR → Refresh QR and scan again.")
                            .setPositiveButton("OK", null).show()
                    }
                }
            }
        }
    }

    internal fun requestReaderNetwork(ready: () -> Unit) {
        val manager = getSystemService(Context.CONNECTIVITY_SERVICE) as android.net.ConnectivityManager
        val busy = manager.allNetworks.any {
            manager.getNetworkCapabilities(it)?.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN) == true
        }
        if (busy) {
            Toast.makeText(this, "Another VPN is active. Turn off the internet pause.", Toast.LENGTH_LONG).show()
            return
        }
        runCatching {
            val consent = android.net.VpnService.prepare(this)
            if (consent == null) ready() else {
                networkConsent = ready
                startActivityForResult(consent, 54)
            }
        }.onFailure {
            networkConsent = null
            Toast.makeText(this, "Local VPN unavailable. Check your VPN settings.", Toast.LENGTH_LONG).show()
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 71) {
            if (!guardRequested()) releaseAdmin()
            if (!adminEnabled()) {
                focusPrefs().edit().remove("request_admin").apply()
                Toast.makeText(this, "Uninstall guard off. Your study timer continues.", Toast.LENGTH_LONG).show()
            }
            refreshStatus()
            return
        }
        if (requestCode != 54) return
        val ready = networkConsent
        networkConsent = null
        if (resultCode == RESULT_OK) ready?.invoke()
        else Toast.makeText(this, "Network pause requires your permission.", Toast.LENGTH_SHORT).show()
    }

    private fun beginSession(url: String, verifier: String?, suggestion: OfflineClock?) {
        val service = Intent(this, CompanionService::class.java)
        val prefs = focusPrefs()
        if (prefs.getBoolean("monitoring_active", false)) return
        if (prefs.getString("focus_mode", "") == StudyRules.LIST && verifier == null) return
        val backup = OfflineClock.start(android.os.SystemClock.elapsedRealtime(),
            prefs.getInt("offline_minutes", 60), bootCounter(), suggestion)
        prefs.edit().saveClock(backup).putString(SessionPassword.KEY, verifier)
            .putString("session_url", url.ifBlank { null })
            .putString("session_id", java.util.UUID.randomUUID().toString())
            .putBoolean("monitoring_active", true)
            .putBoolean("pin_request_attempted", false)
            .apply()
        runCatching { startForegroundService(service) }.onFailure {
            prefs.endSession()
            releaseAdmin()
            Toast.makeText(this, "Could not start monitoring. Please try again.", Toast.LENGTH_LONG).show()
            refreshStatus()
            return
        }
        refreshStatus()
        tools.postDelayed({ if (!isDestroyed && !isFinishing) refreshStatus() }, 1000L)
        if (guardRequested() && !adminEnabled()) {
            if (askForAdmin()) return
            Toast.makeText(this, "Uninstall guard unavailable. Monitoring continues.", Toast.LENGTH_LONG).show()
        }
        if (focusPrefs().getString("focus_mode", "") == StudyRules.PIN) requestScreenPinning()
    }

    private fun pinned() = getSystemService(android.app.ActivityManager::class.java)?.lockTaskModeState
        ?.let { it != android.app.ActivityManager.LOCK_TASK_MODE_NONE } == true

    private fun showTools(active: Boolean) {
        tools.removeCallbacks(timerTick)
        clockView = null
        tools.removeAllViews()
        if (!active) {
            if (adminEnabled()) {
                val notice = card(tools, "Device Admin still active",
                    "Android may take a moment to deactivate it. You can also open Settings → Device admin apps.")
                notice.addView(actionButton("Deactivate StudyLock", sage) {
                    releaseAdmin()
                    tools.postDelayed({ if (!isDestroyed) refreshStatus() }, 1000L)
                })
            }
            return
        }
        val prefs = focusPrefs()
        val mode = prefs.getString("focus_mode", "")
        val title = when (mode) {
            StudyRules.LIST -> if (FocusGuard.connected) "Study list · guard connected" else "Guard disconnected · check Accessibility"
            StudyRules.PIN -> if (pinned()) "✓  Screen pinned" else "Screen not pinned · monitoring only"
            else -> "Alerts only"
        }
        val access = if (mode == StudyRules.LIST) {
            val net = if (!prefs.getBoolean("reader_only", false)) "App internet on"
                else if (CompanionService.running?.networkPaused == true) if (prefs.getBoolean("pause_selected", false)) "Study apps offline" else "Unlisted apps offline"
                else "Network pause inactive"
            net + " · " + prefs.getStringSet("focus_apps", emptySet()).orEmpty().size + " apps allowed\n"
        } else ""
        val panel = card(tools, title, access + "Distraction attempts · " + prefs.getInt("interruptions", 0))
        clockView = label("", 20f, sage, true).also { panel.addView(it) }
        tools.post(timerTick)
        fun add(caption: String, action: () -> Unit) {
            panel.addView(actionButton(caption, Color.rgb(39, 58, 44), action),
                LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(6) })
        }
        if (adminEnabled()) {
            add("Uninstall guard on · turn off") {
                releaseAdmin()
                Toast.makeText(this, "Deactivation requested. Check Settings → Device admin apps if still active.", Toast.LENGTH_LONG).show()
                tools.postDelayed({ if (!isDestroyed) refreshStatus() }, 1000L)
            }
        } else if (mode != StudyRules.ALERT) {
            panel.addView(label("Uninstall guard off", 13f, muted))
        }
        if (mode == StudyRules.PIN && !pinned()) {
            add("Retry screen pinning") {
                prefs.edit().putBoolean("pin_request_attempted", false).apply()
                requestScreenPinning()
                tools.postDelayed({ if (!isDestroyed) refreshStatus() }, 1200L)
            }
            panel.addView(label("If no prompt appears, turn on App pinning in Android Settings.", 13f, gold))
        }
        if (mode == StudyRules.LIST) {
            if (prefs.getBoolean("block_feeds", false)) panel.addView(
                label(if (FeedGuard.connected) "✓  Reels and Shorts filter on" else "Short video filter disconnected", 14f, gold))
            if (prefs.getBoolean("family_filter", false)) panel.addView(label("✓  Adult filter on in Reader", 14f, sage))
        }
        if (!prefs.getString("session_url", null).isNullOrBlank()) {
            add("Reconnect PC manually") {
                val field = EditText(this).apply {
                    hint = "http://PC-IP:17891/?t=…"
                    inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_URI
                    setSingleLine(true)
                }
                android.app.AlertDialog.Builder(this).setTitle("Reconnect without Chrome")
                    .setMessage("Usually reconnection is automatic. If not, paste or type the current link from Phone QR on Windows. Your phone timer and study list stay unchanged.")
                    .setView(field).setNegativeButton("Cancel", null)
                    .setPositiveButton("Reconnect") { _, _ ->
                        val service = CompanionService.running
                        if (service == null) {
                            Toast.makeText(this, "Monitoring service unavailable. Reopen StudyLock.", Toast.LENGTH_LONG).show()
                        } else {
                            service.reconnect(field.text.toString().trim()) { ok ->
                                if (!isDestroyed) Toast.makeText(this,
                                    if (ok) "PC link confirmed · reconnecting" else "Could not confirm PC link. Check Wi-Fi and the current code.",
                                    Toast.LENGTH_LONG).show()
                            }
                        }
                    }.show()
            }
        }
        add("Park a thought on this phone") { localNotes() }
        if (!prefs.getString("session_url", null).isNullOrBlank()) add("Park a thought on PC") {
            val field = EditText(this).apply {
                hint = "Remember this later"
                filters = arrayOf(android.text.InputFilter.LengthFilter(500))
            }
            android.app.AlertDialog.Builder(this).setTitle("Send to paired PC over local Wi-Fi")
                .setView(field).setNegativeButton("Cancel", null)
                .setPositiveButton("Send") { _, _ ->
                    val note = field.text.toString().trim()
                    if (note.isNotEmpty()) CompanionService.running?.park(note) { ok ->
                        Toast.makeText(this, if (ok) "Saved to Parking Lot" else "Delivery unconfirmed · check PC", Toast.LENGTH_LONG).show()
                    }
                }.show()
        }
        fun endEarly() {
            finishPhoneSession()
            runCatching { stopLockTask() }
            refreshStatus()
        }
        val verifier = prefs.getString(SessionPassword.KEY, null)
        if (verifier != null) {
            add("Unlock with password") { passwordDialog(verifier) { endEarly() } }
        } else {
            val current = prefs.getString("session_id", null)
            add("End phone monitoring") {
                android.app.AlertDialog.Builder(this).setTitle("End phone monitoring?")
                    .setMessage("The phone timer and reminders will stop.")
                    .setNegativeButton("Keep studying", null)
                    .setPositiveButton("End monitoring") { _, _ ->
                        if (prefs.getString("session_id", null) == current) endEarly()
                    }.show()
            }
        }
        if (mode != StudyRules.LIST) return
        for (pkg in prefs.getStringSet("focus_apps", emptySet()).orEmpty().sorted()) {
            val launch = packageManager.getLaunchIntentForPackage(pkg) ?: continue
            val titleText = runCatching { packageManager.getApplicationLabel(packageManager.getApplicationInfo(pkg, 0)) }.getOrDefault(pkg)
            add("Open · " + titleText) { runCatching { startActivity(launch) } }
        }
        for (site in prefs.getStringSet("focus_sites", emptySet()).orEmpty().sorted()) {
            add("Read · " + site.take(65)) {
                startActivity(Intent(this, StudyReader::class.java).putExtra("site", site))
            }
        }
    }

    override fun onDestroy() {
        networkConsent = null
        if (endReceiverRegistered) runCatching { unregisterReceiver(sessionEndedReceiver) }
        super.onDestroy()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 31) {
            refreshStatus()
            if (pendingStart && grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) {
                pendingStart = false
                startMonitoring(pendingPhoneOnly)
            } else {
                pendingStart = false
                Toast.makeText(this, "Allow notifications to see the active monitoring status.", Toast.LENGTH_LONG).show()
            }
        }
    }
}

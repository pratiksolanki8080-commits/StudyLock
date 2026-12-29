package com.studylock.companion

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.VpnService
import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.ParcelFileDescriptor
import android.os.Looper
import android.os.PowerManager
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.speech.tts.TextToSpeech
import android.util.Log
import org.json.JSONObject
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetAddress
import java.net.Proxy
import java.util.Locale
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.abs
import kotlin.math.sqrt

class CompanionService : VpnService(), SensorEventListener, TextToSpeech.OnInitListener {
    companion object {
        // Process-local only. A previous app process cannot leave a stale visible flag.
        @Volatile private var resumedActivity: android.app.Activity? = null
        internal fun onStudyResume(activity: android.app.Activity) {
            resumedActivity = activity
            running?.studyReturned()
        }
        internal fun onStudyPause(activity: android.app.Activity) {
            if (resumedActivity === activity) resumedActivity = null
        }

        @Volatile internal var running: CompanionService? = null
            private set
        const val ACTION_SESSION_ENDED = "com.studylock.companion.SESSION_ENDED"
        private const val CHANNEL_ID = "studylock_focus_monitor"
        private const val NOTIFICATION_ID = 4812
        private const val TAG = "StudyLockCompanion"
    }

    private var pause: ParcelFileDescriptor? = null
    val networkPaused get() = pause != null

    // Route only the enumerated launchable apps. An empty allowed-app list
    // would route the entire device, so never establish an empty tunnel.
    private fun startNetworkPause() {
        if (pause != null || !focusPrefs().getBoolean("reader_only", false)) return
        runCatching {
            check(VpnService.prepare(this) == null)
            val home = homePackage()
            val strict = focusPrefs().getBoolean("pause_selected", false)
            val fixed = focusPrefs().getStringSet("session_essentials", emptySet()).orEmpty()
            val apps = packageManager.queryIntentActivities(
                Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0
            ).map { it.activityInfo.packageName }.distinct().filter {
                StudyRules.pauseNetwork(it, packageName, home,
                    it in fixed || isSystemPackage(it) || (!strict && accepts(it)))
            }
            check(apps.isNotEmpty())
            val builder = Builder().setSession("StudyLock · unlisted apps offline")
                .addAddress("192.0.2.1", 32).addRoute("0.0.0.0", 0)
                .addAddress("2001:db8::1", 128).addRoute("::", 0)
            apps.forEach { builder.addAllowedApplication(it) }
            pause = checkNotNull(builder.establish())
        }.onFailure {
            android.widget.Toast.makeText(this, "App guard active, but internet pause failed. Check VPN settings.", android.widget.Toast.LENGTH_LONG).show()
            reportBreach("StudyLock network pause unavailable")
        }
    }

    private fun releaseNetwork() {
        runCatching { pause?.close() }
        pause = null
    }

    override fun onRevoke() {
        handler.post {
            if (running === this && pause != null) {
                releaseNetwork()
                reportBreach("StudyLock network pause disconnected")
                android.widget.Toast.makeText(this, "Internet pause disconnected. App guard still active.", android.widget.Toast.LENGTH_LONG).show()
            }
        }
    }

    private val handler = Handler(Looper.getMainLooper())
    private val network = Executors.newSingleThreadExecutor()
    private val localChecks = Executors.newSingleThreadExecutor()
    private val checking = AtomicBoolean(false)
    @Volatile private var visibleForPc = true
    private var sessionId: String? = null
    private val boot by lazy { bootCounter() }

    private fun current() = running === this && sessionId != null &&
        sessionId == focusPrefs().getString("session_id", null)

    private val pollInFlight = AtomicBoolean(false)
    @Volatile private var sessionUrl = ""
    private var nextDiscoveryAt = 0L
    private var lastMagnitude = 9.81f
    private var lastMotionAt = 0L
    @Volatile private var screenOff = false
    @Volatile private var returnRequired = false
    private val attention = Attention()
    @Volatile private var lastForeground = ""
    @Volatile private var outside = false
    @Volatile private var foregroundEpoch = 0L

    internal fun studyReturned() {
        foregroundEpoch++
        lastForeground = ""
        visibleForPc = true
        outside = false
        attention.reset()
        setReturnRequired(false)
        stopAlarm()
    }

    private var lastReportedExternal = ""
    @Volatile private var lastUsageAccessState: Boolean? = null
    private var alarmActive = false
    private var alarmStartedAt = 0L
    private var alarmStep = 0
    private var ttsReady = false
    private var tts: TextToSpeech? = null
    private var vibration: Vibrator? = null
    @Volatile private var currentConfig = JSONObject()
    private var loopStarted = false
    private var receiverRegistered = false

    private val receiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            when (intent?.action) {
                Intent.ACTION_SCREEN_OFF -> {
                    screenOff = true
                    refreshMotion()
                }
                Intent.ACTION_SCREEN_ON -> {
                    screenOff = false
                    refreshMotion()
                    // The sensor already reported the pickup. Let the foreground settle.
                    studyReturned()
                }
            }
        }
    }

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        vibration = if (Build.VERSION.SDK_INT >= 31) {
            (getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager).defaultVibrator
        } else {
            @Suppress("DEPRECATION")
            getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
        }
        val filter = IntentFilter().apply {
            addAction(Intent.ACTION_SCREEN_OFF)
            addAction(Intent.ACTION_SCREEN_ON)
        }
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(receiver, filter)
        }
        receiverRegistered = true
        val power = getSystemService(Context.POWER_SERVICE) as PowerManager
        screenOff = !power.isInteractive
        returnRequired = getSharedPreferences("studylock", MODE_PRIVATE)
            .getBoolean("return_required", false)
    }

    private var listening = false
    private fun refreshMotion() {
        val needed = running === this && screenOff && pickupEnabled()
        if (listening == needed) return
        val sensors = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        if (!needed) {
            sensors.unregisterListener(this)
            listening = false
            return
        }
        sensors.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)?.let {
            listening = sensors.registerListener(this, it, SensorManager.SENSOR_DELAY_NORMAL)
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (!focusPrefs().getBoolean("monitoring_active", false)) {
            stopSelf()
            return START_NOT_STICKY
        }
        // The local session is authoritative, even on a sticky service restart.
        sessionUrl = focusPrefs().getString("session_url", null).orEmpty()
            .takeIf { it.isNotBlank() && validSessionUrl(it) }.orEmpty()
        if (sessionUrl.isEmpty()) {
            currentConfig = JSONObject()
                .put("voice_alarm", focusPrefs().getBoolean("local_voice", true))
                .put("vibration_alarm", focusPrefs().getBoolean("local_vibrate", true))
        }
        val notification = buildNotification()
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
        sessionId = focusPrefs().getString("session_id", null)
        running = this
        if (focusPrefs().clock().expired(android.os.SystemClock.elapsedRealtime(), boot)) {
            finishPhoneSession()
            return START_NOT_STICKY
        }
        refreshMotion()
        startNetworkPause()
        if (!loopStarted) {
            loopStarted = true
            handler.post(pollRunnable)
        }
        return START_STICKY
    }

    private fun validSessionUrl(value: String): Boolean {
        val uri = runCatching { Uri.parse(value) }.getOrNull() ?: return false
        return uri.scheme == "http" && !uri.host.isNullOrBlank() && !uri.getQueryParameter("t").isNullOrBlank()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            val channel = NotificationChannel(CHANNEL_ID, "StudyLock focus monitoring", NotificationManager.IMPORTANCE_LOW).apply {
                description = "Visible while StudyLock is monitoring a phone focus session."
                setShowBadge(false)
            }
            (getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager).createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val open = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val pending = PendingIntent.getActivity(this, 0, open, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        return if (Build.VERSION.SDK_INT >= 26) {
            Notification.Builder(this, CHANNEL_ID)
                .setSmallIcon(android.R.drawable.ic_lock_idle_lock)
                .setContentTitle("StudyLock is monitoring")
                .setContentText("Tap to return to your study tools or end monitoring.")
                .setContentIntent(pending)
                .setOngoing(true)
                .setCategory(Notification.CATEGORY_SERVICE)
                .build()
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
                .setSmallIcon(android.R.drawable.ic_lock_idle_lock)
                .setContentTitle("StudyLock is monitoring")
                .setContentText("Phone focus companion active.")
                .setContentIntent(pending)
                .setOngoing(true)
                .build()
        }
    }

    // No socket operation or Wi-Fi timeout can stall the local guard or expiry check.
    private val pollRunnable = object : Runnable {
        override fun run() {
            if (!current() || expireOfflineSession()) return
            handler.postDelayed(this, 1800L)
            if (checking.compareAndSet(false, true)) localChecks.execute {
                try {
                    val usageAccess = hasUsageAccess()
                    if (lastUsageAccessState == true && !usageAccess) {
                        reportBreach("Android Usage Access was revoked during the focus session")
                    }
                    lastUsageAccessState = usageAccess
                    val epoch = foregroundEpoch
                    val foreground = if (usageAccess) currentForegroundPackage() else ""
                    val approved = foreground == packageName || accepts(foreground) ||
                        (foreground.isNotBlank() && isSystemPackage(foreground))
                    val status = attention.sample(screenOff, resumedActivity != null,
                        foreground, approved, enabled("app_switch_alarm", true))
                    if (!current() || epoch != foregroundEpoch) return@execute
                    visibleForPc = when (status) {
                        Attention.State.STANDBY -> !returnRequired
                        Attention.State.STUDY -> {
                            lastReportedExternal = ""
                            handler.post { if (current() && epoch == foregroundEpoch && !screenOff) {
                                outside = false
                                setReturnRequired(false)
                                stopAlarm()
                            } }
                            true
                        }
                        Attention.State.CHECKING -> !returnRequired
                        Attention.State.UNKNOWN -> {
                            handler.post { if (current() && epoch == foregroundEpoch && !screenOff) {
                                outside = false
                                stopAlarm()
                            } }
                            false
                        }
                        Attention.State.AWAY -> {
                            handler.post {
                                if (current() && epoch == foregroundEpoch && !screenOff && resumedActivity == null &&
                                    running === this@CompanionService) {
                                    outside = true
                                    setReturnRequired(true)
                                    triggerAlarm()
                                }
                            }
                            if (foreground != lastReportedExternal) {
                                lastReportedExternal = foreground
                                reportBreach("Another app opened: $foreground")
                            }
                            false
                        }
                    }
                } catch (error: Exception) {
                    Log.w(TAG, "Local app check unavailable", error)
                } finally {
                    checking.set(false)
                }
            }
            if (sessionUrl.isEmpty() || !pollInFlight.compareAndSet(false, true)) return
            val expected = sessionId
            network.execute {
                try {
                    val original = sessionUrl
                    val heartbeat = JSONObject().put("visible", visibleForPc)
                    // A successful heartbeat (not just a GET) confirms the PC
                    // recognizes this phone, and returns its current state.
                    var endpoint = original
                    val state = try {
                        postJson("/api/native_heartbeat", heartbeat, original)
                    } catch (failure: Exception) {
                        val now = android.os.SystemClock.elapsedRealtime()
                        if (now < nextDiscoveryAt || !current() || sessionId != expected) throw failure
                        nextDiscoveryAt = now + 8000L
                        endpoint = discoverEndpoint(original) ?: throw failure
                        if (!current() || sessionId != expected) return@execute
                        postJson("/api/native_heartbeat", heartbeat, endpoint)
                    }
                    require(state.getBoolean("ok"))
                    val contact = android.os.SystemClock.elapsedRealtime()
                    val config = state.optJSONObject("android_companion") ?: JSONObject()
                    val ended = state.getBoolean("ended") || !config.optBoolean("enabled", true)
                    handler.post {
                        if (!current() || sessionId != expected || sessionUrl != original) return@post
                        if (expireOfflineSession()) return@post
                        val prefs = focusPrefs()
                        val edit = prefs.edit().saveClock(prefs.clock().withContact(contact, ended))
                        if (ended) {
                            // Stop talking to a closed PC session. Keep local rules and exit password.
                            sessionUrl = ""
                            edit.remove("session_url")
                        } else {
                            sessionUrl = endpoint
                            if (endpoint != original) edit.putString("session_url", endpoint)
                            val oldPickup = pickupEnabled()
                            currentConfig = config
                            if (oldPickup != pickupEnabled()) refreshMotion()
                        }
                        edit.apply()
                    }
                } catch (_: Exception) {
                    // Keep the last validated deadline, including across repeated failures.
                } finally {
                    pollInFlight.set(false)
                }
            }
        }
    }

    private fun currentForegroundPackage(): String {
        val usage = getSystemService(Context.USAGE_STATS_SERVICE) as UsageStatsManager
        val end = System.currentTimeMillis()
        val events = runCatching { usage.queryEvents(end - 5000L, end) }.getOrNull() ?: return lastForeground
        var found = lastForeground
        var resumedClass: String? = null
        val event = UsageEvents.Event()
        while (events.hasNextEvent()) {
            events.getNextEvent(event)
            val resumed = event.eventType == UsageEvents.Event.MOVE_TO_FOREGROUND ||
                (Build.VERSION.SDK_INT >= 29 && event.eventType == UsageEvents.Event.ACTIVITY_RESUMED)
            val paused = Build.VERSION.SDK_INT >= 29 && event.eventType == UsageEvents.Event.ACTIVITY_PAUSED
            if (resumed) {
                found = event.packageName ?: found
                resumedClass = event.className
            }
            // An old Activity can pause after its replacement in the same package resumed.
            if (paused && event.packageName == found &&
                (resumedClass == null || event.className == resumedClass)) found = ""
        }
        // Persist the empty state too: otherwise a stale app name can remain marked
        // foreground after its Activity_PAUSED event has already been consumed.
        lastForeground = found
        return found
    }

    private fun hasUsageAccess(): Boolean {
        val appOps = getSystemService(Context.APP_OPS_SERVICE) as android.app.AppOpsManager
        return appOps.checkOpNoThrow(
            android.app.AppOpsManager.OPSTR_GET_USAGE_STATS,
            android.os.Process.myUid(),
            packageName
        ) == android.app.AppOpsManager.MODE_ALLOWED
    }

    internal fun guardAttempt() {
        if (enabled("app_switch_alarm", true)) reportBreach("App outside the study list")
    }

    internal fun reconnect(endpoint: String, result: (Boolean) -> Unit) {
        if (!current() || !validSessionUrl(endpoint)) { result(false); return }
        val expected = sessionId
        network.execute {
            val ready = runCatching { checkPairing(apiUrl("/api/state", endpoint).toString()) == PairCheck.READY }.getOrDefault(false)
            handler.post {
                if (!current() || expected != sessionId || expireOfflineSession()) {
                    result(false)
                    return@post
                }
                if (ready) {
                    sessionUrl = endpoint
                    val prefs = focusPrefs()
                    prefs.edit().putString("session_url", endpoint)
                        .saveClock(prefs.clock().withContact(-1, true)).apply()
                }
                result(ready)
            }
        }
    }

    internal fun park(note: String, result: (Boolean) -> Unit) {
        if (sessionUrl.isBlank()) { result(false); return }
        network.execute {
            val ok = runCatching { postJson("/api/park", JSONObject().put("text", note)) }.isSuccess
            handler.post { result(ok) }
        }
    }

    private fun pickupEnabled() = enabled("pickup_alarm", true) &&
        focusPrefs().getBoolean("motion_enabled", false)

    override fun onSensorChanged(event: SensorEvent?) {
        if (event == null || event.sensor.type != Sensor.TYPE_ACCELEROMETER) return
        val x = event.values[0]
        val y = event.values[1]
        val z = event.values[2]
        val magnitude = sqrt(x * x + y * y + z * z)
        val movement = abs(magnitude - lastMagnitude)
        lastMagnitude = (lastMagnitude * 0.78f) + (magnitude * 0.22f)
        if (screenOff && movement > 2.35f) {
            val now = System.currentTimeMillis()
            if (now - lastMotionAt > 6500L) {
                lastMotionAt = now
                if (pickupEnabled()) {
                    setReturnRequired(true)
                    triggerAlarm()
                    reportBreach("Phone movement detected while the screen was off")
                }
            }
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit

    private fun setReturnRequired(required: Boolean) {
        if (returnRequired == required) return
        returnRequired = required
        getSharedPreferences("studylock", MODE_PRIVATE).edit()
            .putBoolean("return_required", required)
            .apply()
    }

    private fun enabled(key: String, default: Boolean): Boolean =
        currentConfig.optBoolean(key, default) && currentConfig.optBoolean("enabled", true)

    private fun shouldRemind() = running === this && returnRequired &&
        enabled("enabled", true) && (if (screenOff) pickupEnabled()
        else outside && resumedActivity == null && enabled("app_switch_alarm", true))

    private fun triggerAlarm() {
        if (!shouldRemind()) return
        if (!alarmActive) {
            alarmActive = true
            alarmStartedAt = System.currentTimeMillis()
            alarmStep = 0
            handler.post(alarmRunnable)
        }
    }

    private val alarmRunnable = object : Runnable {
        override fun run() {
            if (!alarmActive) return
            if (!shouldRemind()) { stopAlarm(); return }
            val seconds = currentConfig.optInt("repeat_seconds", 5).coerceIn(3, 30)
            if (enabled("voice_alarm", true) && tts == null) tts = TextToSpeech(this@CompanionService, this@CompanionService)
            speakReminder(alarmStep)
            if (enabled("vibration_alarm", true)) {
                val amplitude = (90 + alarmStep * 45).coerceAtMost(255)
                if (Build.VERSION.SDK_INT >= 26) vibration?.vibrate(VibrationEffect.createOneShot(950L, amplitude))
                else {
                    @Suppress("DEPRECATION")
                    vibration?.vibrate(950L)
                }
            }
            alarmStep = (alarmStep + 1).coerceAtMost(4)
            handler.postDelayed(this, seconds * 1000L)
        }
    }

    private fun speakReminder(step: Int) {
        val volume = when (step) {
            0 -> 0.36f
            1 -> 0.52f
            2 -> 0.68f
            else -> 0.88f
        }
        val phraseOne = currentConfig.optString("phrase_one", "Return to StudyLock.").ifBlank { "Return to StudyLock." }
        val phraseTwo = currentConfig.optString("phrase_two", "Your focus session is still running. Return to StudyLock.")
            .ifBlank { "Your focus session is still running. Return to StudyLock." }
        if (enabled("voice_alarm", true) && ttsReady) {
            val phrase = if (step % 2 == 0) phraseOne else phraseTwo
            val args = Bundle().apply { putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME, volume) }
            tts?.speak(phrase, TextToSpeech.QUEUE_FLUSH, args, "studylock-" + step)
        }
    }

    private fun stopAlarm() {
        if (!alarmActive) return
        alarmActive = false
        handler.removeCallbacks(alarmRunnable)
        runCatching { vibration?.cancel() }
        tts?.stop()
    }

    private fun reportBreach(reason: String) {
        if (!current() || !focusPrefs().clock().online(android.os.SystemClock.elapsedRealtime())) return
        network.execute {
            runCatching { postJson("/api/breach", JSONObject().put("reason", reason)) }
                .onFailure { Log.w(TAG, "Could not report breach", it) }
        }
    }

    private fun apiUrl(path: String, endpoint: String): URL {
        val uri = Uri.parse(endpoint)
        val builder = uri.buildUpon().encodedPath(path).clearQuery()
        uri.getQueryParameter("t")?.let { builder.appendQueryParameter("t", it) }
        return URL(builder.build().toString())
    }

    private fun wifiNetworks(): List<android.net.Network> {
        val manager = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        return manager.allNetworks.filter {
            manager.getNetworkCapabilities(it)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true
        }
    }

    private fun discoverEndpoint(endpoint: String): String? = runCatching {
        val uri = Uri.parse(endpoint)
        val token = uri.getQueryParameter("t") ?: return null
        val port = if (uri.port > 0) uri.port else 80
        val manager = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val wifi = wifiNetworks().firstOrNull()
        val targets = wifi?.let { manager.getLinkProperties(it) }?.linkAddresses.orEmpty().mapNotNull {
            (it.address as? Inet4Address)?.let { address -> PcDiscovery.broadcast(address, it.prefixLength) }
        } + InetAddress.getByName("255.255.255.255")
        val found = DatagramSocket().use { socket ->
            if (wifi != null) wifi.bindSocket(socket)
            PcDiscovery.find(socket, targets, port, token)
        } ?: return null
        uri.buildUpon().encodedAuthority("${found.hostAddress}:$port").build().toString()
    }.getOrNull()

    private fun postJson(path: String, payload: JSONObject, endpoint: String = sessionUrl): JSONObject {
        val url = apiUrl(path, endpoint)
        // A local Wi-Fi network may have no internet while mobile data is the default.
        // Bind to Wi-Fi when the PC is on one of its directly connected subnets.
        val manager = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val address = if (url.host.matches(Regex("[0-9.]+"))) runCatching {
            InetAddress.getByName(url.host)
        }.getOrNull() else null
        val wifi = wifiNetworks().firstOrNull { network ->
            address != null && manager.getLinkProperties(network)?.linkAddresses?.any {
                PcDiscovery.sameSubnet(it.address, address, it.prefixLength)
            } == true
        }
        val connection = (wifi?.openConnection(url, Proxy.NO_PROXY) ?: url.openConnection(Proxy.NO_PROXY)) as HttpURLConnection
        connection.connectTimeout = 2500
        connection.readTimeout = 2500
        connection.instanceFollowRedirects = false
        connection.useCaches = false
        connection.requestMethod = "POST"
        connection.doOutput = true
        connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
        try {
            OutputStreamWriter(connection.outputStream, Charsets.UTF_8).use { it.write(payload.toString()) }
            check(connection.responseCode in 200..299)
            return JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
        } finally {
            connection.disconnect()
        }
    }

    override fun onInit(status: Int) {
        handler.post {
            if (status != TextToSpeech.SUCCESS || running !== this) return@post
            ttsReady = true
            tts?.language = Locale.getDefault()
            if (alarmActive && shouldRemind()) speakReminder(0)
        }
    }

    override fun onTaskRemoved(rootIntent: Intent?) {
        // The foreground service is sticky; Android may recreate it after reclaiming the process.
        super.onTaskRemoved(rootIntent)
    }

    override fun onDestroy() {
        if (running === this) running = null
        releaseNetwork()
        // Service teardown is not authorization to end the saved study session.
        stopAlarm()
        handler.removeCallbacks(pollRunnable)
        val manager = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        manager.unregisterListener(this)
        if (receiverRegistered) runCatching { unregisterReceiver(receiver) }
        tts?.shutdown()
        localChecks.shutdownNow()
        network.shutdownNow()
        super.onDestroy()
    }


}

package com.studylock.companion

/** A missing UsageEvents sample isn't proof that a student opened another app. */
internal class Attention {
    enum class State { STUDY, STANDBY, CHECKING, AWAY, UNKNOWN }
    private var suspect: String? = null

    @Synchronized fun reset() { suspect = null }

    @Synchronized fun sample(screenOff: Boolean, resumed: Boolean, foreground: String,
                             approved: Boolean, watchApps: Boolean): State {
        if (screenOff || resumed || approved || !watchApps) {
            reset()
            return if (screenOff) State.STANDBY else State.STUDY
        }
        val confirmed = suspect == foreground
        suspect = foreground
        return when {
            !confirmed -> State.CHECKING
            foreground.isBlank() -> State.UNKNOWN
            else -> State.AWAY
        }
    }
}

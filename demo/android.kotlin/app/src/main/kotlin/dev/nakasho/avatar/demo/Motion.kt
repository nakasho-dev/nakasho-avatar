package dev.nakasho.avatar.demo

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** モデルに入っている動き。名前は GLB のクリップ名と同じ。 */
enum class Motion(val label: String, val loops: Boolean = false) {
    Idle("待機", true), Walk("ペタペタ歩く", true), Run("走る", true),
    Jump("ジャンプ"), Wave("手をふる"), Bow("おじぎ"),
    Talk("話す", true), Dance("おどる", true), HatToss("帽子投げ"),
    SitDown("すわる"), SitIdle("すわって待機", true), StandUp("立ちあがる"),
}

/** 次に再生する動きを決める。画面と 3D 表示の両方がこれを見る。 */
class MotionPlayer {
    /** [number] は開始のたびに増える。同じ動きの再開も別の Play になる。 */
    data class Play(val motion: Motion, val number: Int)

    var play by mutableStateOf(Play(Motion.Idle, 0))
        private set

    private var next: Motion? = null

    val isSitting: Boolean
        get() = play.motion in listOf(Motion.SitDown, Motion.SitIdle, Motion.StandUp)

    /** ボタンが押された。 */
    fun request(motion: Motion) {
        next = null
        when (play.motion) {
            // すわり終わってから次へ
            Motion.SitDown -> if (motion != Motion.SitDown && motion != Motion.SitIdle) next = motion
            // すわったまま歩き出さないように、先に立つ
            Motion.SitIdle -> if (motion != Motion.SitDown && motion != Motion.SitIdle) {
                start(Motion.StandUp)
                next = motion
            }
            Motion.StandUp -> if (motion != Motion.StandUp) next = motion
            else -> if (motion != Motion.StandUp && !(motion == play.motion && motion.loops)) start(motion)
        }
    }

    /** 一度だけの動きが終わったときに 3D 表示が呼ぶ。古い [ended] は無視する。 */
    fun finished(ended: Play) {
        if (ended != play) return
        val wanted = next
        next = null
        when {
            ended.motion != Motion.SitDown -> start(wanted?.takeIf { it != Motion.StandUp } ?: Motion.Idle)
            wanted == null -> start(Motion.SitIdle)
            else -> {
                start(Motion.StandUp)
                next = wanted
            }
        }
    }

    private fun start(motion: Motion) {
        // 立っている状態からの「すわって待機」は、すわる動きから始める
        val first = if (motion == Motion.SitIdle && play.motion != Motion.SitDown) Motion.SitDown else motion
        play = Play(first, play.number + 1)
    }
}

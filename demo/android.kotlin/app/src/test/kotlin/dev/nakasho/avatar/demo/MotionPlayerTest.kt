package dev.nakasho.avatar.demo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class MotionPlayerTest {
    private val player = MotionPlayer()
    private val motion get() = player.play.motion

    private fun finish() = player.finished(player.play)

    @Test
    fun oneTimeClipReturnsToIdle() {
        player.request(Motion.Wave)
        finish()
        assertEquals(Motion.Idle, motion)
    }

    @Test
    fun sitIdleFromStandingSitsDownFirst() {
        player.request(Motion.SitIdle)
        assertEquals(Motion.SitDown, motion)
        finish()
        assertEquals(Motion.SitIdle, motion)
    }

    @Test
    fun walkWhileSittingStandsUpFirst() {
        sit()
        player.request(Motion.Walk)
        assertEquals(Motion.StandUp, motion)
        finish()
        assertEquals(Motion.Walk, motion)
    }

    @Test
    fun requestWhileSittingDownWaits() {
        player.request(Motion.SitDown)
        player.request(Motion.Dance)
        assertEquals(Motion.SitDown, motion)
        finish()
        assertEquals(Motion.StandUp, motion)
        finish()
        assertEquals(Motion.Dance, motion)
    }

    @Test
    fun standUpEndsInIdle() {
        sit()
        player.request(Motion.StandUp)
        assertEquals(Motion.StandUp, motion)
        finish()
        assertEquals(Motion.Idle, motion)
    }

    @Test
    fun laterSitDownCancelsTheWaitingMotion() {
        player.request(Motion.SitDown)
        player.request(Motion.Walk)
        player.request(Motion.SitDown)
        finish()
        assertEquals(Motion.SitIdle, motion)
    }

    @Test
    fun oneTimeClipStartsAgain() {
        player.request(Motion.Wave)
        val first = player.play
        player.request(Motion.Wave)
        assertNotEquals(first, player.play)
    }

    @Test
    fun loopingClipDoesNotStartAgain() {
        player.request(Motion.Walk)
        val first = player.play
        player.request(Motion.Walk)
        assertEquals(first, player.play)
    }

    @Test
    fun oldFinishedIsIgnored() {
        player.request(Motion.Wave)
        val wave = player.play
        player.request(Motion.Dance)
        player.finished(wave)
        assertEquals(Motion.Dance, motion)
    }

    private fun sit() {
        player.request(Motion.SitDown)
        finish()
    }
}

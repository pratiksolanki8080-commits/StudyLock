package com.studylock.companion

import org.junit.Assert.*
import org.junit.Test
import java.net.Inet4Address
import java.net.InetAddress

class PcDiscoveryTest {
    private val token = "0123456789abcdef".repeat(2)
    private val nonce = "00112233445566778899aabbccddeeff"

    @Test fun protocolMatchesWindowsAndRejectsWrongSession() {
        assertEquals("SL1 $nonce bcec9521f587864f930eceadef4e45f5950682ebb1c0535ce2b3ff9142d6310c",
            PcDiscovery.request(token, nonce))
        val reply = "SL1 $nonce c72d961a0d0b538659d43f2bf5bc64a1919098bd630212465a705e6f12eb55c7"
        assertTrue(PcDiscovery.validReply(token, nonce, reply))
        assertFalse(PcDiscovery.validReply("a".repeat(32), nonce, reply))
        assertFalse(PcDiscovery.validReply(token, "b".repeat(32), reply))
        assertFalse(PcDiscovery.validReply(token, nonce, reply + "x"))
    }

    @Test fun directedBroadcastAndWifiSubnetUsePrefix() {
        val pc = InetAddress.getByName("192.168.7.5") as Inet4Address
        assertEquals("192.168.7.255", PcDiscovery.broadcast(pc, 24)?.hostAddress)
        assertEquals("192.168.7.63", PcDiscovery.broadcast(pc, 26)?.hostAddress)
        assertNull(PcDiscovery.broadcast(pc, 32))
        assertTrue(PcDiscovery.sameSubnet(pc, InetAddress.getByName("192.168.7.6"), 26))
        assertFalse(PcDiscovery.sameSubnet(pc, InetAddress.getByName("192.168.7.70"), 26))
    }
}

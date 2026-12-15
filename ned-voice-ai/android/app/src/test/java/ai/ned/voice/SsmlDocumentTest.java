package ai.ned.voice;

import org.junit.Test;
import static org.junit.Assert.*;

public class SsmlDocumentTest {
    @Test public void plainTextRemainsSupported() throws Exception {
        SsmlDocument parsed = SsmlDocument.parse("Halo dunia.");
        assertEquals(1, parsed.segments.size());
        assertEquals("Halo dunia.", parsed.segments.get(0).text);
        assertTrue(parsed.warnings.isEmpty());
    }

    @Test public void breakCreatesRealPauseSegment() throws Exception {
        SsmlDocument parsed = SsmlDocument.parse("<speak>Halo<break time=\"750ms\"/>dunia.</speak>");
        assertEquals(3, parsed.segments.size());
        assertEquals("Halo", parsed.segments.get(0).text);
        assertEquals(750, parsed.segments.get(1).pauseAfterMs);
        assertEquals("dunia.", parsed.segments.get(2).text);
    }

    @Test public void subAliasReplacesSpokenText() throws Exception {
        SsmlDocument parsed = SsmlDocument.parse("<speak>Gunakan <sub alias=\"kecerdasan buatan\">AI</sub>.</speak>");
        assertEquals("Gunakan kecerdasan buatan.", parsed.segments.get(0).text);
    }

    @Test public void unsupportedAcousticControlsAreReported() throws Exception {
        SsmlDocument parsed = SsmlDocument.parse("<speak><prosody rate=\"slow\"><emphasis>Halo</emphasis></prosody></speak>");
        assertEquals("Halo", parsed.segments.get(0).text);
        assertEquals(2, parsed.warnings.size());
    }

    @Test public void externalEntitiesAreRejected() throws Exception {
        try {
            SsmlDocument.parse("<!DOCTYPE speak [<!ENTITY x SYSTEM \"file:///etc/passwd\">]><speak>&x;</speak>");
            fail("DOCTYPE/external entity must be rejected");
        } catch (Exception expected) {
            assertNotNull(expected);
        }
    }

    @Test public void breakDurationIsBounded() throws Exception {
        SsmlDocument parsed = SsmlDocument.parse("<speak>A<break time=\"99s\"/>B</speak>");
        assertEquals(5000, parsed.segments.get(1).pauseAfterMs);
    }
}

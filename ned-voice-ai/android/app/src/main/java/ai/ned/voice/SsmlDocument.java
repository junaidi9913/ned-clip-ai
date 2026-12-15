package ai.ned.voice;



import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

import java.io.StringReader;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.xml.sax.InputSource;

/**
 * Safe, deliberately conservative SSML subset parser.
 * It preserves text, applies explicit breaks and substitution aliases, and reports
 * controls that the current PocketTTS model cannot yet perform acoustically.
 */
public final class SsmlDocument {
    public static final class Segment {
        public final String text;
        public final int pauseAfterMs;
        private Segment(String text, int pauseAfterMs) {
            this.text = text;
            this.pauseAfterMs = pauseAfterMs;
        }
        static Segment speech(String text) { return new Segment(text, 0); }
        static Segment pause(int ms) { return new Segment("", ms); }
    }

    public final List<Segment> segments;
    public final List<String> warnings;
    private SsmlDocument(List<Segment> segments, List<String> warnings) {
        this.segments = Collections.unmodifiableList(segments);
        this.warnings = Collections.unmodifiableList(warnings);
    }

    public static SsmlDocument parse(String source) throws Exception {
        if (source == null || source.trim().isEmpty()) throw new IllegalArgumentException("Naskah kosong.");
        String input = source.trim();
        if (input.length() > 1_048_576) throw new IllegalArgumentException("Naskah terlalu besar (maksimal 1 MB).");
        if (!input.startsWith("<")) {
            return new SsmlDocument(new ArrayList<>(Collections.singletonList(Segment.speech(input))),
                    new ArrayList<String>());
        }
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(false);
        setFeature(factory, XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        setFeature(factory, "http://apache.org/xml/features/disallow-doctype-decl", true);
        setFeature(factory, "http://xml.org/sax/features/external-general-entities", false);
        setFeature(factory, "http://xml.org/sax/features/external-parameter-entities", false);
        setFeature(factory, "http://apache.org/xml/features/nonvalidating/load-external-dtd", false);
        try { factory.setAttribute("http://javax.xml.XMLConstants/property/accessExternalDTD", ""); } catch (Exception ignored) {}
        try { factory.setAttribute("http://javax.xml.XMLConstants/property/accessExternalSchema", ""); } catch (Exception ignored) {}
        Document document = factory.newDocumentBuilder().parse(new InputSource(new StringReader(input)));
        Element root = document.getDocumentElement();
        if (root == null || !"speak".equalsIgnoreCase(root.getTagName())) {
            throw new IllegalArgumentException("SSML harus memiliki elemen akar <speak>.");
        }
        List<Segment> segments = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        StringBuilder speech = new StringBuilder();
        walk(root, speech, segments, warnings);
        flush(speech, segments);
        if (segments.isEmpty()) throw new IllegalArgumentException("SSML tidak berisi teks untuk dibacakan.");
        return new SsmlDocument(segments, warnings);
    }

    private static void setFeature(DocumentBuilderFactory f, String name, boolean value) throws Exception {
        f.setFeature(name, value);
    }

    private static void walk(Node node, StringBuilder speech, List<Segment> segments,
                             List<String> warnings) {
        NodeList children = node.getChildNodes();
        for (int i = 0; i < children.getLength(); i++) {
            Node child = children.item(i);
            if (child.getNodeType() == Node.TEXT_NODE || child.getNodeType() == Node.CDATA_SECTION_NODE) {
                speech.append(child.getNodeValue());
                continue;
            }
            if (child.getNodeType() != Node.ELEMENT_NODE) continue;
            Element element = (Element) child;
            String tag = element.getTagName().toLowerCase(Locale.ROOT);
            if ("break".equals(tag)) {
                flush(speech, segments);
                segments.add(Segment.pause(parseBreak(element, warnings)));
            } else if ("sub".equals(tag)) {
                String alias = element.getAttribute("alias");
                if (!alias.isEmpty()) speech.append(alias);
                else walk(element, speech, segments, warnings);
            } else {
                if ("prosody".equals(tag)) warnings.add("prosody: rate/pitch/volume belum dapat diterapkan secara akustik oleh model saat ini.");
                else if ("emphasis".equals(tag)) warnings.add("emphasis: penekanan suara belum didukung model saat ini; teks tetap dibaca.");
                else if ("phoneme".equals(tag)) warnings.add("phoneme: IPA/phoneme belum diterapkan; teks asli tetap dibaca.");
                else if ("say-as".equals(tag)) warnings.add("say-as: normalisasi khusus belum diterapkan; teks dibaca apa adanya.");
                else if (!"speak".equals(tag) && !"p".equals(tag) && !"s".equals(tag)
                        && !"voice".equals(tag) && !"lang".equals(tag)) {
                    warnings.add("Tag <" + tag + "> belum dikenal; isi teks tetap dipertahankan.");
                }
                walk(element, speech, segments, warnings);
            }
        }
    }

    private static int parseBreak(Element element, List<String> warnings) {
        String time = element.getAttribute("time").trim().toLowerCase(Locale.ROOT);
        if (!time.isEmpty()) {
            try {
                double value;
                if (time.endsWith("ms")) value = Double.parseDouble(time.substring(0, time.length() - 2));
                else if (time.endsWith("s")) value = Double.parseDouble(time.substring(0, time.length() - 1)) * 1000.0;
                else throw new NumberFormatException();
                if (Double.isNaN(value) || Double.isInfinite(value)) throw new NumberFormatException();
                return (int) Math.max(0, Math.min(5000, Math.round(value)));
            } catch (NumberFormatException ignored) {
                warnings.add("Nilai break time tidak valid; jeda default 300 ms digunakan.");
                return 300;
            }
        }
        String strength = element.getAttribute("strength").toLowerCase(Locale.ROOT);
        if (strength.isEmpty()) return 300;
        if ("none".equals(strength)) return 0;
        if ("x-weak".equals(strength)) return 100;
        if ("weak".equals(strength)) return 200;
        if ("medium".equals(strength)) return 350;
        if ("strong".equals(strength)) return 600;
        if ("x-strong".equals(strength)) return 900;
        warnings.add("Nilai break strength tidak dikenal; jeda default 300 ms digunakan.");
        return 300;
    }

    private static void flush(StringBuilder speech, List<Segment> segments) {
        String value = speech.toString().replaceAll("\\s+", " ").trim();
        if (!value.isEmpty()) segments.add(Segment.speech(value));
        speech.setLength(0);
    }
}

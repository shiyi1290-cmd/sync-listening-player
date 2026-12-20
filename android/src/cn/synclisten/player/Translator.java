package cn.synclisten.player;

import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtException;
import ai.onnxruntime.OrtSession;
import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.nio.LongBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** One instance per serial translation job. Both model files stay on the device. */
public final class Translator implements AutoCloseable {
    // Paraphrase idioms in their financial / evaluative contexts, not literal uses
    // of "penny", a person saying "I'm OK", or "just OK the document".
    private static final Pattern EXPENSE = Pattern.compile(
            "(?i)\\b((?:cost(?:s|ing)?|worth|pay(?:s|ing)?|paid|spend(?:s|ing)?|spent|"
            + "earn(?:s|ed|ing)?|makes?|made|saves?|saved|fetch(?:es|ed)?|(?:sold|sells?|went) for)"
            + "(?: (?:me|you|us|him|her|them|(?:my|our|your|his|her|their|the) [a-z]+))?) a pretty penny\\b");
    private static final Pattern AVERAGE = Pattern.compile(
            "(?i)\\b(is|are|was|were) just ok(?:ay)?\\b(?=$|[.,;!?]| (?:but|and)\\b)");
    private static final Pattern HESITATION = Pattern.compile("(?i)^(?:h+m+|u+m+|e+rm+|u+h+|m{2,}|mm[- ]hmm)([.!?…]*)$");
    private static final Pattern DUPLICATE = Pattern.compile("^(.{1,64}?[。！？!?])\\s*\\1$");
    private static final Pattern EMPHASIS = Pattern.compile("(?i)\\b([a-z]+)[, !?.-]+\\1\\b|[.!?]\\s+\\S");
    private final OrtEnvironment env = OrtEnvironment.getEnvironment();
    private final OrtSession encoder, decoder;
    private final Map<String, Piece> pieces = new HashMap<>(44000);
    private final String[] tokens;
    private final int language, eos, start, unknown, limit;
    private int longest;
    private final FloatBuffer logits;

    private static final class Piece {
        final int id;
        final double score;
        Piece(int id, double score) { this.id = id; this.score = score; }
    }

    public Translator(File modelDir) throws Exception {
        File vocabulary = new File(modelDir, "tokenizer_runtime.json");
        JSONObject spec = new JSONObject(new String(Files.readAllBytes(vocabulary.toPath()), StandardCharsets.UTF_8));
        language = spec.getJSONArray("sourcePrefixTokenIds").getInt(0); // >>cmn_Hans<<
        eos = spec.getInt("eosTokenId");
        start = spec.getInt("decoderStartTokenId");
        unknown = spec.getInt("unknownTokenId");
        limit = spec.getInt("maxLength");
        JSONArray source = spec.getJSONArray("sourcePieces");
        for (int i = 3; i < source.length(); ++i) { // Skip model control pieces.
            JSONObject entry = source.getJSONObject(i);
            String text = entry.getString("piece");
            longest = Math.max(longest, text.length());
            pieces.put(text, new Piece(entry.getInt("vocabularyId"), entry.getDouble("score")));
        }
        JSONArray target = spec.getJSONArray("targetTokens");
        tokens = new String[target.length()];
        for (int i = 0; i < tokens.length; ++i) tokens[i] = target.getString(i);
        // This model returns all previous rows each step. Reuse one native output buffer
        // instead of copying the entire, growing logits tensor onto the Java heap.
        logits = ByteBuffer.allocateDirect(limit * tokens.length * 4)
                .order(ByteOrder.nativeOrder()).asFloatBuffer();
        try (OrtSession.SessionOptions opts = new OrtSession.SessionOptions()) {
            opts.setIntraOpNumThreads(2);
            opts.setInterOpNumThreads(1);
            opts.addConfigEntry("session.intra_op.allow_spinning", "0");
            opts.setMemoryPatternOptimization(false);
            encoder = env.createSession(new File(modelDir, "encoder_model_quantized.onnx").getPath(), opts);
            try {
                decoder = env.createSession(new File(modelDir, "decoder_model_quantized.onnx").getPath(), opts);
            } catch (Exception ex) {
                encoder.close();
                throw ex;
            }
        }
    }

    /** Unigram SentencePiece: choose the highest-scoring segmentation by dynamic programming. */
    private int[] encode(String text) {
        String s = "\u2581" + text.replace(' ', '\u2581');
        int n = s.length();
        double[] score = new double[n + 1];
        Arrays.fill(score, Double.NEGATIVE_INFINITY);
        score[0] = 0;
        int[] back = new int[n + 1], id = new int[n + 1];
        for (int i = 0; i < n; ++i) {
            if (score[i] == Double.NEGATIVE_INFINITY) continue;
            int next = i + Character.charCount(s.codePointAt(i));
            for (int j = next; j <= n && j <= i + longest; ++j) {
                Piece piece = pieces.get(s.substring(i, j));
                if (piece == null && j != next) continue;
                double value = score[i] + (piece == null ? -25 : piece.score);
                if (value > score[j]) {
                    back[j] = i;
                    id[j] = piece == null ? unknown : piece.id;
                    score[j] = value;
                }
            }
        }
        int[] result = new int[n];
        int pos = n;
        for (int i = n; i > 0; i = back[i]) {
            if (id[i] != unknown || pos == n || result[pos] != unknown) result[--pos] = id[i];
        }
        return Arrays.copyOfRange(result, pos, n);
    }

    static String paraphrase(String text) {
        String clarified = EXPENSE.matcher(text).replaceAll("$1 a large sum of money");
        return AVERAGE.matcher(clarified).replaceAll("$1 nothing special");
    }

    // If greedy decoding is stuck cycling, terminate on the first copy of the
    // repeated phrase. Do not trim normal reduplication (人人, 看看) or numbers.
    static boolean stopCycle(StringBuilder text) {
        int end = text.length();
        for (int width = 1; width <= Math.min(32, end / 3); width++) {
            int begin = end - 3 * width;
            boolean repeats = true, han = false;
            for (int i = begin; i < end - width; i++) {
                char c = text.charAt(i);
                if (c != text.charAt(i + width)) { repeats = false; break; }
                if (c >= '\u3400' && c <= '\u9fff') han = true;
            }
            if (repeats && han) {
                text.setLength(begin + width);
                return true;
            }
        }
        return false;
    }

    public String translate(String en) throws Exception {
        String text = Normalizer.normalize(en, Normalizer.Form.NFKC)
                .replace('\u2019', '\'').replaceAll("[\\s\\p{Z}]+", " ").trim();
        if (text.isEmpty()) return "";
        Matcher pause = HESITATION.matcher(text);
        if (pause.matches()) {
            String mark = pause.group(1);
            return "嗯" + (mark.contains("?") ? "？" : mark.contains("!") ? "！"
                    : mark.length() > 1 ? "……" : "。");
        }
        boolean allowRepeat = EMPHASIS.matcher(text).find();
        int[] ids = encode(paraphrase(text));
        StringBuilder result = new StringBuilder();
        for (int i = 0; i < ids.length;) {
            int end = Math.min(ids.length, i + 60);
            // For long text prefer a sentence boundary, then a clause, then a word.
            if (end < ids.length) {
                int word = -1, clause = -1;
                for (int j = end; j > i + 15; --j) {
                    String token = tokens[ids[j - 1]];
                    if (".!?".contains(token)) { clause = j; break; }
                    if (clause < 0 && ",;:".contains(token)) clause = j;
                    if (word < 0 && tokens[ids[j]].startsWith("\u2581")) word = j;
                }
                if (clause > 0) end = clause;
                else if (word > 0) end = word;
            }
            long[] input = new long[end - i + 2];
            input[0] = language;
            for (int j = i; j < end; ++j) input[j - i + 1] = ids[j];
            input[input.length - 1] = eos;
            result.append(run(input, allowRepeat));
            i = end;
        }
        String zh = result.toString().replace('\u2581', ' ').trim();
        return allowRepeat ? zh : DUPLICATE.matcher(zh).replaceFirst("$1");
    }

    private OnnxTensor row(long[] values, int n) throws OrtException {
        return OnnxTensor.createTensor(env, LongBuffer.wrap(values, 0, n), new long[]{1, n});
    }

    private String run(long[] ids, boolean allowRepeat) throws Exception {
        long[] mask = new long[ids.length];
        Arrays.fill(mask, 1L);
        try (OnnxTensor src = row(ids, ids.length); OnnxTensor attention = row(mask, ids.length)) {
            Map<String, OnnxTensor> feed = new HashMap<>();
            feed.put("input_ids", src);
            feed.put("attention_mask", attention);
            try (OrtSession.Result encoded = encoder.run(feed)) {
                feed.clear();
                feed.put("encoder_attention_mask", attention);
                feed.put("encoder_hidden_states", (OnnxTensor) encoded.get(0));
                long[] history = new long[limit + 1];
                history[0] = start;
                StringBuilder decoded = new StringBuilder();
                for (int step = 1; step <= limit; ++step) {
                    if (Thread.currentThread().isInterrupted()) throw new InterruptedException();
                    logits.limit(step * tokens.length);
                    try (OnnxTensor input = row(history, step);
                         OnnxTensor output = OnnxTensor.createTensor(env, logits.slice(),
                                 new long[]{1, step, tokens.length})) {
                        feed.put("input_ids", input);
                        try (OrtSession.Result result = decoder.run(feed, Collections.singletonMap("logits", output))) {
                            int offset = (step - 1) * tokens.length, best = eos;
                            float high = Float.NEGATIVE_INFINITY;
                            for (int i = 0; i < tokens.length; ++i) {
                                float value = logits.get(offset + i);
                                if (value > high && i != start && i != unknown) { high = value; best = i; }
                            }
                            if (best == eos) break;
                            history[step] = best;
                            decoded.append(tokens[best]);
                            if (!allowRepeat && stopCycle(decoded)) break;
                        }
                    }
                }
                return decoded.toString();
            }
        }
    }

    @Override public void close() throws OrtException {
        try { decoder.close(); } finally { encoder.close(); }
    }
}

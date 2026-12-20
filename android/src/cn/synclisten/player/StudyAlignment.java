package cn.synclisten.player;

import org.json.JSONArray;
import org.json.JSONObject;
import java.util.*;

/** Preserve supplied wording. Derive its timing from ordered ASR token anchors. */
final class StudyAlignment {
    private final List<String> ref = new ArrayList<>(), heard = new ArrayList<>();
    private final List<Double> begin = new ArrayList<>(), end = new ArrayList<>();
    private final int[] anchor;

    private StudyAlignment(List<String> lines, JSONArray rows, int[] offsets) throws Exception {
        for (int i = 0; i < lines.size(); i++) {
            offsets[i] = ref.size();
            ref.addAll(StudyFiles.tokens(lines.get(i)));
            if (offsets[i] == ref.size()) ref.add("");
        }
        offsets[lines.size()] = ref.size();
        for (int i = 0; i < rows.length(); i++) {
            JSONObject row = rows.getJSONObject(i);
            List<String> words = StudyFiles.tokens(row.optString("en"));
            double a = row.getDouble("start"), b = row.getDouble("end");
            int total = 0;
            for (String word : words) total += word.length();
            int position = 0;
            for (String word : words) {
                heard.add(word);
                begin.add(a + (b - a) * position / total);
                position += word.length();
                end.add(a + (b - a) * position / total);
            }
        }
        anchor = new int[ref.size()];
        Arrays.fill(anchor, -1);
        matchRange(0, ref.size(), 0, heard.size());
    }

    /** Split large inputs near a shared phrase. Only materialise a small traceback matrix. */
    private void matchRange(int a, int b, int c, int d) {
        int n = b - a, m = d - c;
        if (n == 0 || m == 0) return;
        if (Math.max(n, m) > 192) {
            int mid = a + n / 2, target = c + m / 2, run = 0;
            if (Math.min(n, m) >= 12) {
                int radius = Math.min(36, n / 6);
                Map<List<String>, Integer> phrases = new HashMap<>();
                for (int i = mid - radius; i <= mid + radius; i++) {
                    List<String> key = ref.subList(i, i + 4);
                    if (!phrases.containsKey(key) || Math.abs(i - mid) < Math.abs(phrases.get(key) - mid)) phrases.put(key, i);
                }
                double best = Double.MAX_VALUE;
                for (int j = c; j <= d - 4; j++) {
                    Integer i = phrases.get(heard.subList(j, j + 4));
                    if (i == null) continue;
                    double distance = Math.abs((double)(i-a)/n - (double)(j-c)/m);
                    if (distance < best) { best = distance; mid = i; target = j; run = 4; }
                }
            }
            matchRange(a, mid, c, target);
            for (int k = 0; k < run; k++) anchor[mid+k] = target+k;
            matchRange(mid + run, b, target + run, d);
            return;
        }
        int[] row = new int[m + 1];
        byte[][] trace = new byte[n][m];
        for (int j = 0; j <= m; j++) row[j] = j;
        for (int i = 0; i < n; i++) {
            int diagonal = row[0]; row[0] = i+1;
            for (int j = 0; j < m; j++) {
                int cost = diagonal + (ref.get(a+i).equals(heard.get(c+j)) ? 0 : 1);
                diagonal = row[j+1];
                if (diagonal + 1 < cost) { cost = diagonal + 1; trace[i][j] = 1; }
                if (row[j]+1 < cost) { cost = row[j]+1; trace[i][j] = 2; }
                row[j+1] = cost;
            }
        }
        for (int i = n-1, j = m-1; i >= 0 && j >= 0; ) {
            byte step = trace[i][j];
            if (step == 0 && ref.get(a+i).equals(heard.get(c+j))) anchor[a+i] = c+j;
            if (step != 2) i--;
            if (step != 1) j--;
        }
    }

    static JSONArray match(List<String> lines, JSONArray rows) throws Exception {
        int[] offsets = new int[lines.size()+1];
        StudyAlignment t = new StudyAlignment(lines, rows, offsets);
        double start = rows.getJSONObject(0).getDouble("start");
        double stop = rows.getJSONObject(rows.length()-1).getDouble("end");
        if (stop - start < lines.size() * .001) throw new IllegalArgumentException("原文句数过多，请核对音频");
        double[] times = new double[2*t.anchor.length];
        int[] weights = new int[times.length];
        Arrays.fill(times, Double.NaN);
        int weight = 0;
        for (int i = 0; i < t.anchor.length; i++) {
            weights[2*i] = weight;
            weight += Math.max(1, t.ref.get(i).length());
            weights[2*i+1] = weight;
            if (t.anchor[i] < 0) continue;
            times[2*i] = t.begin.get(t.anchor[i]);
            times[2*i+1] = t.end.get(t.anchor[i]);
        }
        if (Double.isNaN(times[0])) times[0] = start;
        if (Double.isNaN(times[times.length-1])) times[times.length-1] = stop;
        for (int i = 1, prev = 0; i < times.length; i++) {
            if (Double.isNaN(times[i])) continue;
            int width = Math.max(1, weights[i] - weights[prev]);
            for (int j = prev+1; j < i; j++)
                times[j] = times[prev] + (times[i]-times[prev]) * (weights[j]-weights[prev]) / width;
            prev = i;
        }
        JSONArray out = new JSONArray();
        for (int i = 0; i < lines.size(); i++) {
            double latest = stop - .001 * (lines.size()-i-1);
            double a = Math.max(start, Math.min(latest-.001, times[2*offsets[i]]));
            double b = Math.max(a+.001, Math.min(latest, times[2*offsets[i+1]-1]));
            out.put(new JSONObject().put("en", lines.get(i)).put("zh", "").put("start", a).put("end", b));
            start = b;
        }
        // Unmatched words between adjacent anchors may have no available time.
        for (int i = 0; i < out.length(); i++) {
            JSONObject row = out.getJSONObject(i);
            if (row.getDouble("end") - row.getDouble("start") >= .04) continue;
            int first = Math.max(0, i-1);
            while (i < out.length()-1 && out.getJSONObject(i).getDouble("end") - out.getJSONObject(i).getDouble("start") < .04) i++;
            double a = out.getJSONObject(first).getDouble("start"), b = out.getJSONObject(i).getDouble("end");
            int width = offsets[i+1]-offsets[first];
            for (int j = first; j <= i; j++) {
                out.getJSONObject(j).put("start", a + (b-a)*(offsets[j]-offsets[first])/width)
                        .put("end", a + (b-a)*(offsets[j+1]-offsets[first])/width);
            }
        }
        return out;
    }
}

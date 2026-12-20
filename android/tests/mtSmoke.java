package cn.synclisten.player;

import java.io.File;

public class mtSmoke {
    public static void main(String[] args) throws Exception {
        try (Translator mt = new Translator(new File(args[0]))) {
            if (!mt.translate("  \n ").isEmpty()) throw new AssertionError("blank input");
            for (String literal : new String[] {"A pretty penny lay on the table.",
                    "Please just OK the document.", "I am okay.", "The food is not just okay, it is great."}) {
                if(!literal.equals(Translator.paraphrase(literal))) throw new AssertionError("False idiom: "+literal);
            }
            for (String ordinary : new String[]{"人人都说好", "看看", "2000000", "……"}) {
                if (Translator.stopCycle(new StringBuilder(ordinary))) throw new AssertionError("False repeat: "+ordinary);
            }
            StringBuilder repeated = new StringBuilder("今天下午\u2581开会\u2581开会\u2581开会");
            if(!Translator.stopCycle(repeated) || !"今天下午\u2581开会".contentEquals(repeated))
                throw new AssertionError("Repeated phrase loop");
            if(!"速度。".equals(mt.translate("The speed."))) throw new AssertionError("Repeated short phrase");
            String[][] inputs = {
                {"Good morning.", "早"},
                {"Hmm.", "嗯。"},
                {"Umm?", "嗯？"},
                {"It cost them a pretty penny.", "一大笔钱"},
                {"The repairs cost us a pretty penny.", "一大笔钱"},
                {"That old watch is worth a pretty penny.", "一大笔钱"},
                {"I would say the food is just okay.", "没什么特别"},
                {"The meal was just OK.", "没什么特别"},
                {"The train will arrive at the station in ten minutes.", "车"},
                {"Where is the nearest hospital?", "医院"},
                {"Please open your books and turn to page twenty.", "书"},
                {"The conference will be held on Tuesday, and the meeting room on the second floor "
                    + "will remain closed until then. To avoid having to wait in the hallway, "
                    + "please make sure that the doors have been unlocked before arriving. "
                    + "If you are unable to attend the event, please call my assistant and leave "
                    + "a message with your full name and a telephone number so that I can contact "
                    + "you when I return to the office.", "办公室"}
            };
            for (String[] test : inputs) {
                String input = test[0];
                long t = System.nanoTime();
                String translation = mt.translate(input);
                System.out.printf("%s -> %s (%d ms)%n", input, translation, (System.nanoTime() - t) / 1_000_000);
                if (!translation.contains(test[1]) || translation.contains(">>"))
                    throw new AssertionError("Expected translation containing " + test[1]);
            }
        }
    }
}

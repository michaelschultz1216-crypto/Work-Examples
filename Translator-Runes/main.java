
import javax.swing.*;
import java.awt.*;
import java.awt.datatransfer.StringSelection;
import java.util.HashMap;
import java.util.Map;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;
import java.io.IOException;

public class Main {

    private static final Map<Character, String> RUNES = buildRunicMap();

    private static Map<Character, String> buildRunicMap() {
        Map<Character, String> m = new HashMap<>();

        m.put('A', "ᚨ");
        m.put('B', "ᛒ");
        m.put('D', "ᛞ");
        m.put('E', "ᛖ");
        m.put('F', "ᚠ");
        m.put('G', "ᚷ");
        m.put('H', "ᚺ");
        m.put('I', "ᛁ");
        m.put('J', "ᛃ");
        m.put('K', "ᚲ");
        m.put('L', "ᛚ");
        m.put('M', "ᛗ");
        m.put('N', "ᚾ");
        m.put('O', "ᛟ");
        m.put('P', "ᛈ");
        m.put('R', "ᚱ");
        m.put('S', "ᛊ");
        m.put('T', "ᛏ");
        m.put('U', "ᚢ");
        m.put('W', "ᚹ");
        m.put('Z', "ᛉ");

        m.put('C', "ᚲ");
        m.put('V', "ᚢ");
        m.put('Y', "ᛁ");
        m.put('X', "ᚲᛊ");
        m.put('Q', "ᚲᚹ");

        return m;
    }

    private static final String WORD_SEP = "᛬";

    public static String encodeToRunes(String input) {

        StringBuilder out = new StringBuilder();

        for (int i = 0; i < input.length(); i++) {

            char ch = input.charAt(i);

            if (ch == ' ') {
                if (out.length() > 0 &&
                    out.charAt(out.length() - 1) != ' ') {
                    out.append(' ');
                }

                out.append(WORD_SEP).append(' ');
                continue;
            }

            String mapped = RUNES.get(Character.toUpperCase(ch));

            if (mapped != null) {
                out.append(mapped);
            } else {
                out.append(ch);
            }
        }

        return out.toString().stripTrailing();
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(Main::createGUI);
    }

    public static void createGUI() {

        JFrame frame = new JFrame("Elder Futhark Encoder");
        frame.setSize(800, 700);
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        frame.setLocationRelativeTo(null);
        frame.setLayout(new BorderLayout(10, 10));

        JTextArea inputArea = new JTextArea();
        inputArea.setFont(new Font("Monospaced", Font.PLAIN, 16));
        inputArea.setLineWrap(true);
        inputArea.setWrapStyleWord(true);

        JScrollPane inputScroll = new JScrollPane(inputArea);
        inputScroll.setBorder(
            BorderFactory.createTitledBorder("Input Text")
        );

        JTextArea outputArea = new JTextArea();
        outputArea.setFont(findRunicFont());
        outputArea.setLineWrap(true);
        outputArea.setWrapStyleWord(true);
        outputArea.setEditable(false);

        JScrollPane outputScroll = new JScrollPane(outputArea);
        outputScroll.setBorder(
            BorderFactory.createTitledBorder("Elder Futhark Output")
        );

        JButton translateButton = new JButton("Translate");

        translateButton.addActionListener(e -> {
            String input = inputArea.getText();
            outputArea.setText(encodeToRunes(input));
        });

        JPanel translatePanel = new JPanel();
        translatePanel.add(translateButton);

        JPanel upperPanel = new JPanel(new BorderLayout());
        upperPanel.add(inputScroll, BorderLayout.CENTER);
        upperPanel.add(translatePanel, BorderLayout.SOUTH);

        JPanel textPanel = new JPanel(new GridLayout(2, 1, 10, 10));
        textPanel.setBorder(
            BorderFactory.createEmptyBorder(10, 10, 0, 10)
        );

        textPanel.add(upperPanel);
        textPanel.add(outputScroll);

        frame.add(textPanel, BorderLayout.CENTER);

        JButton copyButton = new JButton("Copy Output");
        JButton clearButton = new JButton("Clear");
        JButton saveButton = new JButton("Save to File");
        JButton closeButton = new JButton("Close");

        copyButton.addActionListener(e -> {

            StringSelection selection =
                new StringSelection(outputArea.getText());

            Toolkit.getDefaultToolkit()
                .getSystemClipboard()
                .setContents(selection, null);
        });

        clearButton.addActionListener(e -> {
            inputArea.setText("");
            outputArea.setText("");
        });

        saveButton.addActionListener(e -> {

            JFileChooser fileChooser = new JFileChooser();
            fileChooser.setSelectedFile(
                new java.io.File("output.txt")
            );

            int result = fileChooser.showSaveDialog(frame);

            if (result == JFileChooser.APPROVE_OPTION) {

                java.io.File file = fileChooser.getSelectedFile();

                if (file.exists()) {
                    int overwrite = JOptionPane.showConfirmDialog(
                        frame,
                        "This file already exists. Overwrite it?",
                        "Confirm Overwrite",
                        JOptionPane.YES_NO_OPTION
                    );

                    if (overwrite != JOptionPane.YES_OPTION) {
                        return;
                    }
                }

                try {
                    Files.writeString(
                        file.toPath(),
                        outputArea.getText(),
                        StandardCharsets.UTF_8
                    );

                    JOptionPane.showMessageDialog(
                        frame,
                        "File saved successfully."
                    );

                } catch (IOException ex) {

                    JOptionPane.showMessageDialog(
                        frame,
                        "Unable to save file: " + ex.getMessage(),
                        "Error",
                        JOptionPane.ERROR_MESSAGE
                    );
                }
            }
        });

        closeButton.addActionListener(e -> frame.dispose());

        JPanel buttonPanel = new JPanel();

        buttonPanel.add(copyButton);
        buttonPanel.add(clearButton);
        buttonPanel.add(saveButton);
        buttonPanel.add(closeButton);

        frame.add(buttonPanel, BorderLayout.SOUTH);

        frame.setVisible(true);
    }

    private static Font findRunicFont() {

        String sample = "ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃᛇᛈᛉᛊᛏᛒᛖᛗᛚᛜᛞᛟ᛬";

        Font preferred = new Font(
            "Segoe UI Historic", Font.PLAIN, 22
        );

        if (preferred.canDisplayUpTo(sample) == -1) {
            return preferred;
        }

        Font[] fonts = GraphicsEnvironment
            .getLocalGraphicsEnvironment()
            .getAllFonts();

        for (Font font : fonts) {
            if (font.canDisplayUpTo(sample) == -1) {
                return font.deriveFont(22f);
            }
        }

        return new Font("Dialog", Font.PLAIN, 22);
    }
}

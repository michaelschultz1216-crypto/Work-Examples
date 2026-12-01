
import javax.swing.*;
import java.awt.*;
import java.util.ArrayList;
import java.util.List;

public class Main {

    public static void main(String[] args) {
        SwingUtilities.invokeLater(Main::createGUI);
    }

    public static void createGUI() {

        JFrame frame = new JFrame("Alphabetizer");
        frame.setSize(800, 600);
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        frame.setLocationRelativeTo(null);
        frame.setLayout(new BorderLayout());

        JTextArea textArea = new JTextArea();
        textArea.setFont(new Font("Monospaced", Font.PLAIN, 14));

        JScrollPane scrollPane = new JScrollPane(textArea);
        frame.add(scrollPane, BorderLayout.CENTER);

        JButton alphabetizeButton = new JButton("Alphabetize");
        JButton closeButton = new JButton("Close");

        alphabetizeButton.addActionListener(e -> {

            String[] input = textArea.getText().split("\\R");
            List<String> lines = new ArrayList<>();

            for (String line : input) {
                if (!line.trim().isEmpty()) {
                    lines.add(line);
                }
            }

            lines.sort(String.CASE_INSENSITIVE_ORDER);

            textArea.setText(String.join("\n", lines));
        });

        closeButton.addActionListener(e -> frame.dispose());

        JPanel buttonPanel = new JPanel();
        buttonPanel.add(alphabetizeButton);
        buttonPanel.add(closeButton);

        frame.add(buttonPanel, BorderLayout.SOUTH);

        frame.setVisible(true);
    }
}

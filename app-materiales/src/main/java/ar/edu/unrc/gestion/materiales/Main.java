package ar.edu.unrc.gestion.materiales;

import org.flowable.engine.ProcessEngine;

import javax.swing.JOptionPane;
import javax.swing.SwingUtilities;
import javax.swing.UIManager;

/**
 * Punto de entrada de la aplicación de escritorio "Preparar materiales".
 */
public class Main {

    public static void main(String[] args) {
        configurarLookAndFeel();

        ProcessEngine processEngine;
        try {
            processEngine = FlowableEngineFactory.crearProcessEngine();
        } catch (Exception ex) {
            SwingUtilities.invokeLater(() -> JOptionPane.showMessageDialog(
                    null,
                    "No se pudo conectar con Flowable / PostgreSQL:\n" + ex.getMessage(),
                    "Error de inicio",
                    JOptionPane.ERROR_MESSAGE));
            return;
        }

        Runtime.getRuntime().addShutdownHook(new Thread(processEngine::close));

        SwingUtilities.invokeLater(() -> mostrarLoginYVentana(processEngine));
    }

    private static void mostrarLoginYVentana(ProcessEngine processEngine) {
        LoginDialog login = new LoginDialog(null, processEngine.getIdentityService());
        login.setVisible(true);

        String usuario = login.getUsuarioAutenticado();
        if (usuario == null) {
            processEngine.close();
            System.exit(0);
            return;
        }

        TareasFrame frame = new TareasFrame(
                processEngine,
                usuario,
                () -> mostrarLoginYVentana(processEngine));
        frame.setVisible(true);
    }

    private static void configurarLookAndFeel() {
        try {
            for (UIManager.LookAndFeelInfo info : UIManager.getInstalledLookAndFeels()) {
                if ("Nimbus".equals(info.getName())) {
                    UIManager.setLookAndFeel(info.getClassName());
                    return;
                }
            }
        } catch (Exception ignored) {
            // Si Nimbus no está disponible, se usa el Look & Feel por defecto.
        }
    }
}

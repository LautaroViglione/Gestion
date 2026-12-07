package ar.edu.unrc.gestion.materiales;

import org.flowable.engine.IdentityService;
import org.flowable.idm.api.Group;

import javax.swing.BorderFactory;
import javax.swing.JButton;
import javax.swing.JDialog;
import javax.swing.JLabel;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JPasswordField;
import javax.swing.JTextField;
import javax.swing.SwingWorker;
import java.awt.BorderLayout;
import java.awt.Font;
import java.awt.Frame;
import java.awt.GridBagConstraints;
import java.awt.GridBagLayout;
import java.awt.Insets;
import java.util.List;

/**
 * Diálogo modal de inicio de sesión contra Flowable IDM.
 */
public class LoginDialog extends JDialog {

    public static final String GRUPO_REQUERIDO = "administracion";

    private final IdentityService identityService;
    private final JTextField txtUsuario = new JTextField(18);
    private final JPasswordField txtClave = new JPasswordField(18);
    private final JButton btnIngresar = new JButton("Ingresar");
    private final JButton btnCancelar = new JButton("Cancelar");

    private String usuarioAutenticado;

    public LoginDialog(Frame owner, IdentityService identityService) {
        super(owner, "Preparar materiales - Iniciar sesión", true);
        this.identityService = identityService;
        construirUI();
        pack();
        setResizable(false);
        setLocationRelativeTo(owner);
    }

    private void construirUI() {
        JPanel root = new JPanel(new BorderLayout(12, 12));
        root.setBorder(BorderFactory.createEmptyBorder(16, 18, 16, 18));

        JLabel lblTitulo = new JLabel("Acceso a Preparar materiales");
        lblTitulo.setFont(lblTitulo.getFont().deriveFont(Font.BOLD, 15f));
        root.add(lblTitulo, BorderLayout.NORTH);

        JPanel form = new JPanel(new GridBagLayout());
        GridBagConstraints gbc = new GridBagConstraints();
        gbc.insets = new Insets(6, 4, 6, 4);
        gbc.anchor = GridBagConstraints.WEST;

        gbc.gridx = 0;
        gbc.gridy = 0;
        form.add(new JLabel("Usuario:"), gbc);

        gbc.gridx = 1;
        gbc.fill = GridBagConstraints.HORIZONTAL;
        form.add(txtUsuario, gbc);

        gbc.gridx = 0;
        gbc.gridy = 1;
        gbc.fill = GridBagConstraints.NONE;
        form.add(new JLabel("Contraseña:"), gbc);

        gbc.gridx = 1;
        gbc.fill = GridBagConstraints.HORIZONTAL;
        form.add(txtClave, gbc);

        root.add(form, BorderLayout.CENTER);

        JPanel acciones = new JPanel();
        acciones.add(btnIngresar);
        acciones.add(btnCancelar);
        root.add(acciones, BorderLayout.SOUTH);

        getRootPane().setDefaultButton(btnIngresar);

        btnIngresar.addActionListener(e -> intentarLogin());
        btnCancelar.addActionListener(e -> {
            usuarioAutenticado = null;
            dispose();
        });

        setContentPane(root);
    }

    private void intentarLogin() {
        String usuario = txtUsuario.getText().trim();
        String clave = new String(txtClave.getPassword());

        if (usuario.isEmpty() || clave.isEmpty()) {
            JOptionPane.showMessageDialog(this,
                    "Ingresá usuario y contraseña.",
                    "Datos incompletos",
                    JOptionPane.WARNING_MESSAGE);
            return;
        }

        setControlesHabilitados(false);

        SwingWorker<Boolean, Void> worker = new SwingWorker<>() {
            private String errorMensaje;

            @Override
            protected Boolean doInBackground() {
                if (!identityService.checkPassword(usuario, clave)) {
                    errorMensaje = "Usuario o contraseña incorrectos.";
                    return false;
                }

                List<Group> grupos = identityService.createGroupQuery()
                        .groupMember(usuario)
                        .list();

                boolean pertenece = grupos.stream()
                        .anyMatch(g -> GRUPO_REQUERIDO.equalsIgnoreCase(g.getId()));

                if (!pertenece) {
                    errorMensaje = "El usuario no pertenece al grupo '" + GRUPO_REQUERIDO + "'.";
                    return false;
                }
                return true;
            }

            @Override
            protected void done() {
                setControlesHabilitados(true);
                try {
                    if (Boolean.TRUE.equals(get())) {
                        usuarioAutenticado = usuario;
                        dispose();
                    } else {
                        JOptionPane.showMessageDialog(LoginDialog.this,
                                errorMensaje,
                                "Acceso denegado",
                                JOptionPane.ERROR_MESSAGE);
                        txtClave.setText("");
                        txtClave.requestFocusInWindow();
                    }
                } catch (Exception ex) {
                    JOptionPane.showMessageDialog(LoginDialog.this,
                            "Error al validar credenciales: " + ex.getMessage(),
                            "Error de conexión",
                            JOptionPane.ERROR_MESSAGE);
                }
            }
        };
        worker.execute();
    }

    private void setControlesHabilitados(boolean habilitado) {
        txtUsuario.setEnabled(habilitado);
        txtClave.setEnabled(habilitado);
        btnIngresar.setEnabled(habilitado);
        btnCancelar.setEnabled(habilitado);
    }

    public String getUsuarioAutenticado() {
        return usuarioAutenticado;
    }
}

package ar.edu.unrc.gestion.materiales;

import org.flowable.engine.ProcessEngine;
import org.flowable.engine.RuntimeService;
import org.flowable.engine.TaskService;
import org.flowable.task.api.Task;

import javax.swing.BorderFactory;
import javax.swing.JButton;
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JTable;
import javax.swing.ListSelectionModel;
import javax.swing.SwingWorker;
import javax.swing.table.DefaultTableModel;
import java.awt.BorderLayout;
import java.awt.FlowLayout;
import java.awt.Font;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Ventana principal para listar, reclamar y completar tareas "Preparar materiales".
 */
public class TareasFrame extends JFrame {

    private static final String TASK_KEY = "Material";
    private static final String TASK_NAME = "Preparar materiales";

    private final ProcessEngine processEngine;
    private final TaskService taskService;
    private final RuntimeService runtimeService;
    private final String usuario;
    private final Runnable onCerrarSesion;

    private final DefaultTableModel tableModel;
    private final JTable tablaTareas;
    private final JButton btnActualizar = new JButton("Actualizar");
    private final JButton btnReclamar = new JButton("Reclamar tarea");
    private final JButton btnCompletar = new JButton("Completar tarea");
    private final JButton btnCerrarSesion = new JButton("Cerrar sesión");
    private final JLabel lblEstado = new JLabel("Listo.");

    private List<TaskRow> filasActuales = new ArrayList<>();

    public TareasFrame(ProcessEngine processEngine, String usuario, Runnable onCerrarSesion) {
        super("Preparar materiales - Flowable");
        this.processEngine = processEngine;
        this.taskService = processEngine.getTaskService();
        this.runtimeService = processEngine.getRuntimeService();
        this.usuario = usuario;
        this.onCerrarSesion = onCerrarSesion;

        this.tableModel = new DefaultTableModel(
                new Object[]{"ID Tarea", "Instancia", "Curso / Empresa", "Fecha de creación", "Estado"}, 0) {
            @Override
            public boolean isCellEditable(int row, int column) {
                return false;
            }
        };

        this.tablaTareas = new JTable(tableModel);
        construirUI();
        cargarTareas();
    }

    private void construirUI() {
        setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        setSize(880, 480);
        setLocationRelativeTo(null);

        JPanel root = new JPanel(new BorderLayout(10, 10));
        root.setBorder(BorderFactory.createEmptyBorder(12, 14, 12, 14));

        // Barra superior
        JPanel topBar = new JPanel(new BorderLayout(8, 8));
        JLabel lblUsuario = new JLabel("Usuario: " + usuario);
        lblUsuario.setFont(lblUsuario.getFont().deriveFont(Font.BOLD, 13f));
        topBar.add(lblUsuario, BorderLayout.WEST);

        JPanel botones = new JPanel(new FlowLayout(FlowLayout.RIGHT, 8, 0));
        botones.add(btnActualizar);
        botones.add(btnReclamar);
        botones.add(btnCompletar);
        botones.add(btnCerrarSesion);
        topBar.add(botones, BorderLayout.EAST);

        root.add(topBar, BorderLayout.NORTH);

        // Tabla central
        tablaTareas.setSelectionMode(ListSelectionModel.SINGLE_SELECTION);
        tablaTareas.setRowHeight(24);
        tablaTareas.getTableHeader().setReorderingAllowed(false);
        tablaTareas.getSelectionModel().addListSelectionListener(e -> {
            if (!e.getValueIsAdjusting()) {
                actualizarBotonesSegunSeleccion();
            }
        });

        root.add(new JScrollPane(tablaTareas), BorderLayout.CENTER);

        // Barra inferior de estado
        root.add(lblEstado, BorderLayout.SOUTH);

        btnReclamar.setEnabled(false);
        btnCompletar.setEnabled(false);

        btnActualizar.addActionListener(e -> cargarTareas());
        btnReclamar.addActionListener(e -> reclamarSeleccionada());
        btnCompletar.addActionListener(e -> completarSeleccionada());
        btnCerrarSesion.addActionListener(e -> {
            dispose();
            if (onCerrarSesion != null) {
                onCerrarSesion.run();
            }
        });

        setContentPane(root);
    }

    private void cargarTareas() {
        setOperacionEnCurso(true, "Cargando tareas...");

        SwingWorker<List<TaskRow>, Void> worker = new SwingWorker<>() {
            @Override
            protected List<TaskRow> doInBackground() {
                List<Task> tasks = taskService.createTaskQuery()
                        .or()
                            .taskDefinitionKey(TASK_KEY)
                            .taskName(TASK_NAME)
                        .endOr()
                        .taskCandidateOrAssigned(usuario)
                        .orderByTaskCreateTime().asc()
                        .list();

                SimpleDateFormat sdf = new SimpleDateFormat("yyyy-MM-dd HH:mm");
                List<TaskRow> rows = new ArrayList<>();

                for (Task t : tasks) {
                    String cursoEmpresa = obtenerResumenInstancia(t.getProcessInstanceId());
                    String fecha = t.getCreateTime() != null ? sdf.format(t.getCreateTime()) : "-";
                    String estado = usuario.equals(t.getAssignee())
                            ? "Asignada a mí"
                            : "Disponible para reclamar";
                    rows.add(new TaskRow(t.getId(), t.getProcessInstanceId(), cursoEmpresa, fecha, estado, t.getAssignee()));
                }
                return rows;
            }

            @Override
            protected void done() {
                try {
                    filasActuales = get();
                    tableModel.setRowCount(0);
                    for (TaskRow r : filasActuales) {
                        tableModel.addRow(new Object[]{
                                r.taskId, r.processInstanceId, r.cursoEmpresa, r.fechaCreacion, r.estado
                        });
                    }
                    setOperacionEnCurso(false, "Tareas encontradas: " + filasActuales.size());
                } catch (Exception ex) {
                    setOperacionEnCurso(false, "Error al cargar tareas.");
                    mostrarError("No se pudieron cargar las tareas: " + ex.getMessage());
                }
                actualizarBotonesSegunSeleccion();
            }
        };
        worker.execute();
    }

    private String obtenerResumenInstancia(String processInstanceId) {
        if (processInstanceId == null) {
            return "-";
        }
        Map<String, Object> vars = runtimeService.getVariables(processInstanceId);
        String curso = primerTexto(vars, "nombreCurso", "curso", "nombre_curso");
        String empresa = primerTexto(vars, "empresa", "nombreEmpresa", "razonSocial");

        if (curso != null && empresa != null) {
            return curso + " / " + empresa;
        }
        if (curso != null) {
            return curso;
        }
        if (empresa != null) {
            return empresa;
        }
        return "-";
    }

    private String primerTexto(Map<String, Object> vars, String... keys) {
        for (String k : keys) {
            Object val = vars.get(k);
            if (val != null) {
                String s = String.valueOf(val).trim();
                if (!s.isEmpty()) {
                    return s;
                }
            }
        }
        return null;
    }

    private void reclamarSeleccionada() {
        TaskRow row = getFilaSeleccionada();
        if (row == null || row.assignee != null) {
            return;
        }

        setOperacionEnCurso(true, "Reclamando tarea " + row.taskId + "...");

        SwingWorker<Void, Void> worker = new SwingWorker<>() {
            @Override
            protected Void doInBackground() {
                taskService.claim(row.taskId, usuario);
                return null;
            }

            @Override
            protected void done() {
                try {
                    get();
                    cargarTareas();
                } catch (Exception ex) {
                    setOperacionEnCurso(false, "Error al reclamar tarea.");
                    mostrarError("No se pudo reclamar la tarea (puede haber sido tomada por otro usuario): " + ex.getMessage());
                    cargarTareas();
                }
            }
        };
        worker.execute();
    }

    private void completarSeleccionada() {
        TaskRow row = getFilaSeleccionada();
        if (row == null || !usuario.equals(row.assignee)) {
            return;
        }

        int confirm = JOptionPane.showConfirmDialog(
                this,
                "¿Confirmás completar la tarea " + row.taskId + " (" + row.cursoEmpresa + ")?",
                "Confirmar completado",
                JOptionPane.YES_NO_OPTION,
                JOptionPane.QUESTION_MESSAGE);

        if (confirm != JOptionPane.YES_OPTION) {
            return;
        }

        setOperacionEnCurso(true, "Completando tarea " + row.taskId + "...");

        SwingWorker<Void, Void> worker = new SwingWorker<>() {
            @Override
            protected Void doInBackground() {
                taskService.complete(row.taskId);
                return null;
            }

            @Override
            protected void done() {
                try {
                    get();
                    cargarTareas();
                } catch (Exception ex) {
                    setOperacionEnCurso(false, "Error al completar tarea.");
                    mostrarError("No se pudo completar la tarea: " + ex.getMessage());
                    cargarTareas();
                }
            }
        };
        worker.execute();
    }

    private TaskRow getFilaSeleccionada() {
        int idx = tablaTareas.getSelectedRow();
        if (idx < 0 || idx >= filasActuales.size()) {
            return null;
        }
        return filasActuales.get(idx);
    }

    private void actualizarBotonesSegunSeleccion() {
        TaskRow row = getFilaSeleccionada();
        if (row == null) {
            btnReclamar.setEnabled(false);
            btnCompletar.setEnabled(false);
            return;
        }
        btnReclamar.setEnabled(row.assignee == null || row.assignee.isBlank());
        btnCompletar.setEnabled(usuario.equals(row.assignee));
    }

    private void setOperacionEnCurso(boolean enCurso, String mensaje) {
        btnActualizar.setEnabled(!enCurso);
        btnCerrarSesion.setEnabled(!enCurso);
        if (enCurso) {
            btnReclamar.setEnabled(false);
            btnCompletar.setEnabled(false);
        }
        lblEstado.setText(mensaje);
    }

    private void mostrarError(String mensaje) {
        JOptionPane.showMessageDialog(this, mensaje, "Error", JOptionPane.ERROR_MESSAGE);
    }

    private static final class TaskRow {
        final String taskId;
        final String processInstanceId;
        final String cursoEmpresa;
        final String fechaCreacion;
        final String estado;
        final String assignee;

        TaskRow(String taskId, String processInstanceId, String cursoEmpresa,
                String fechaCreacion, String estado, String assignee) {
            this.taskId = taskId;
            this.processInstanceId = processInstanceId;
            this.cursoEmpresa = cursoEmpresa;
            this.fechaCreacion = fechaCreacion;
            this.estado = estado;
            this.assignee = assignee;
        }
    }
}

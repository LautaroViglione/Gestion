package curso.flowable;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.ExecutionListener;

public class FinProcesoListener implements ExecutionListener {
    private static final long serialVersionUID = 1L;

    @Override
    public void notify(DelegateExecution execution) {
        Object res = execution.getVariable("resultadoProceso");
        String estado = (res != null) ? res.toString() : "FINALIZADO";
        String instanceId = execution.getProcessInstanceId();

        String url = System.getenv("INSTITUCION_DB_URL");
        if (url == null || url.isBlank()) url = "jdbc:postgresql://postgres:5432/institucion";
        String user = System.getenv("POSTGRES_USER");
        if (user == null || user.isBlank()) user = "flowable";
        String pass = System.getenv("POSTGRES_PASSWORD");
        if (pass == null || pass.isBlank()) pass = "flowable";

        try (Connection conn = DriverManager.getConnection(url, user, pass);
             PreparedStatement ps = conn.prepareStatement(
                     "UPDATE cursos SET estado = ? WHERE process_instance_id = ?")) {
            ps.setString(1, estado);
            ps.setString(2, instanceId);
            ps.executeUpdate();
        } catch (Exception e) {
            System.err.println("Error actualizando estado en BD institucion: " + e.getMessage());
        }
    }
}

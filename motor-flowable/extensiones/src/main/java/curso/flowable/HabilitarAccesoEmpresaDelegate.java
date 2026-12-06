package curso.flowable;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.JavaDelegate;

public class HabilitarAccesoEmpresaDelegate implements JavaDelegate {
    @Override
    public void execute(DelegateExecution execution) {
        String instanceId = execution.getProcessInstanceId();
        String url = System.getenv("INSTITUCION_DB_URL");
        if (url == null || url.isBlank()) url = "jdbc:postgresql://postgres:5432/institucion";
        String user = System.getenv("POSTGRES_USER");
        if (user == null || user.isBlank()) user = "flowable";
        String pass = System.getenv("POSTGRES_PASSWORD");
        if (pass == null || pass.isBlank()) pass = "flowable";

        try (Connection conn = DriverManager.getConnection(url, user, pass);
             PreparedStatement q = conn.prepareStatement(
                     "SELECT e.id, e.cuit FROM cursos c JOIN empresas e ON c.empresa_id = e.id WHERE c.process_instance_id = ?")) {
            q.setString(1, instanceId);
            try (ResultSet rs = q.executeQuery()) {
                if (rs.next()) {
                    int empresaId = rs.getInt("id");
                    String cuit = rs.getString("cuit").replaceAll("[^0-9]", "");
                    try (PreparedStatement ins = conn.prepareStatement(
                            "INSERT INTO cuentas_empresa (empresa_id, username, password_hash) VALUES (?, ?, ?) ON CONFLICT (empresa_id) DO NOTHING")) {
                        ins.setInt(1, empresaId);
                        ins.setString(2, "emp_" + cuit);
                        ins.setString(3, "1234");
                        ins.executeUpdate();
                    }
                    execution.setVariable("usuarioEmpresa", "emp_" + cuit);
                }
            }
        } catch (Exception e) {
            System.err.println("Error habilitando cuenta de empresa: " + e.getMessage());
        }
    }
}

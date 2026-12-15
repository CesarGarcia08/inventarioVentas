-- Rol de PostgreSQL de solo lectura para el servidor MCP de Percha (RN-25, ADR-03).
--
-- Quién lo ejecuta: un administrador de PostgreSQL (superusuario, o un rol con CREATEROLE que sea
-- dueño de las tablas), en pgAdmin, CONECTADO A LA BASE DE LA APLICACIÓN (por ejemplo `percha`):
-- los GRANT valen para la base a la que se está conectado. Es idempotente: se puede correr de nuevo.
--
-- No contiene ninguna contraseña. Después de correrlo, el administrador la asigna a mano, en otra
-- consulta que NO se guarda en el repositorio:
--     ALTER ROLE mcp_lector PASSWORD '<clave>';
-- y esa clave va en MCP_DATABASE_URL (ver .env.example).
--
-- Permisos: SELECT tabla por tabla, solo las que usan las cinco herramientas. NO se usa
-- `GRANT ... ON ALL TABLES`: daría acceso a `usuarios` (correos y hashes de contraseña). Si una
-- herramienta nueva necesita otra tabla, hay que agregar aquí su propio GRANT y volver a correr el
-- script. `alertas_stock` (issue #11) NO se concede a propósito: ninguna herramienta la usa (`stock_bajo`
-- lee `variantes`), y las alertas las lee el administrador por `GET /api/alertas-stock`.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'mcp_lector') THEN
        CREATE ROLE mcp_lector LOGIN;
    END IF;
END
$$;

-- Atributos fijos, sin privilegios de administración. Si el rol ya existía, se corrigen.
-- default_transaction_read_only es una SEGUNDA capa (la sesión puede cambiarla): la protección real
-- son los permisos de abajo.
ALTER ROLE mcp_lector WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    CONNECTION LIMIT 5;
ALTER ROLE mcp_lector SET default_transaction_read_only = on;

-- Un rol que ya existía no debe heredar permisos de otros roles: se quitan sus membresías.
-- (Si quien ejecuta el script no puede quitarlas, PostgreSQL falla con un error claro.)
DO $$
DECLARE
    padre name;
BEGIN
    FOR padre IN
        SELECT r.rolname
        FROM pg_auth_members m
        JOIN pg_roles r ON r.oid = m.roleid
        JOIN pg_roles h ON h.oid = m.member
        WHERE h.rolname = 'mcp_lector'
    LOOP
        EXECUTE 'REVOKE ' || quote_ident(padre) || ' FROM mcp_lector';
    END LOOP;
END
$$;

-- Se parte de cero: se revoca todo privilegio previo de mcp_lector (revocar es seguro; no cambia
-- los permisos de PUBLIC ni de otros roles). Luego se concede lo mínimo.
-- TEMP (tablas temporales) lo concede PUBLIC por defecto y NO se revoca: afectaría a otros roles.
-- Es una limitación aceptada: una tabla temporal no toca los datos de Percha.
DO $$
BEGIN
    EXECUTE 'REVOKE ALL ON DATABASE ' || quote_ident(current_database()) || ' FROM mcp_lector';
    EXECUTE 'GRANT CONNECT ON DATABASE ' || quote_ident(current_database()) || ' TO mcp_lector';
END
$$;
REVOKE ALL ON SCHEMA public FROM mcp_lector;
GRANT USAGE ON SCHEMA public TO mcp_lector;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM mcp_lector;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM mcp_lector;

-- Solo SELECT, tabla por tabla (nunca `GRANT ... ON ALL TABLES`: incluiría `usuarios`).
GRANT SELECT ON TABLE categorias, productos, variantes, ventas, detalle_venta, devoluciones,
    detalle_devolucion TO mcp_lector;

-- `usuarios` queda sin ningún privilegio (ya se revocó arriba; se repite a propósito).
REVOKE ALL ON TABLE usuarios FROM mcp_lector;

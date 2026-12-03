/**
 * TurnoSimple - Cliente API y Utilidades Compartidas
 * Detecta automáticamente si corre sobre Python (server.py) o Apache/XAMPP (PHP).
 */
const TurnoApp = (() => {
    const isPhp = window.location.protocol === "file:" || window.location.pathname.includes("/public/");

    function apiUrl(endpoint, params = {}) {
        let url = "";
        if (!isPhp) {
            url = `/api/${endpoint}`;
        } else {
            // Mapeo automático a endpoints PHP en ../api/
            if (endpoint === "categorias") {
                url = "../api/negocios.php?categorias=1";
            } else if (endpoint === "negocios") {
                url = "../api/negocios.php";
            } else if (endpoint.startsWith("negocios/")) {
                const slug = endpoint.split("/")[1];
                url = `../api/negocios.php?slug=${encodeURIComponent(slug)}`;
            } else if (endpoint === "auth/login") {
                url = "../api/auth.php";
            } else if (endpoint === "horarios-disponibles") {
                url = "../api/citas.php";
            } else if (endpoint === "citas/consultar") {
                url = "../api/citas.php";
            } else if (endpoint === "citas") {
                url = "../api/citas.php";
            } else if (endpoint === "admin/dashboard") {
                url = "../api/citas.php?dashboard=1";
            } else if (endpoint === "admin/citas/estado") {
                url = "../api/citas.php";
            } else if (endpoint === "admin/servicios" || endpoint === "admin/horarios") {
                url = "../api/servicios.php";
            }
        }

        const qs = new URLSearchParams(params).toString();
        if (qs) {
            url += (url.includes("?") ? "&" : "?") + qs;
        }
        return url;
    }

    async function get(endpoint, params = {}) {
        const res = await fetch(apiUrl(endpoint, params));
        return res.json();
    }

    async function post(endpoint, body = {}) {
        const payload = { ...body };
        if (isPhp) {
            if (endpoint === "admin/citas/estado") payload.action = "estado";
            if (endpoint === "admin/horarios") payload.action = "horarios";
        }
        const res = await fetch(apiUrl(endpoint), {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        return res.json();
    }

    function showToast(msg) {
        let el = document.getElementById("ts-toast");
        if (!el) {
            el = document.createElement("div");
            el.id = "ts-toast";
            el.className = "toast";
            document.body.appendChild(el);
        }
        el.textContent = msg;
        el.classList.add("show");
        clearTimeout(el._timer);
        el._timer = setTimeout(() => el.classList.remove("show"), 3200);
    }

    function getSession() {
        try {
            return JSON.parse(localStorage.getItem("turnosimple_session") || "null");
        } catch {
            return null;
        }
    }

    function setSession(data) {
        localStorage.setItem("turnosimple_session", JSON.stringify(data));
    }

    function clearSession() {
        localStorage.removeItem("turnosimple_session");
    }

    function bookingUrlForSlug(slug) {
        const base = window.location.href.substring(0, window.location.href.lastIndexOf("/") + 1);
        return `${base}reservar.html?negocio=${encodeURIComponent(slug)}`;
    }

    return {
        get,
        post,
        showToast,
        getSession,
        setSession,
        clearSession,
        bookingUrlForSlug
    };
})();

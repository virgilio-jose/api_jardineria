import {
  apiRequest,
  getCollectionPath,
  getItemPath,
  getRole,
  getToken,
  loadOrderOptions,
  login,
  setRole,
  setToken,
} from "./api.js";
import { TITLES } from "./config.js";
import { renderFilters, updateFilteredResults as refreshFilteredResults } from "./filters.js";
import {
  escapeHtml,
  formToPayload,
  renderEmployeeOrderForm,
  renderForm,
  renderTable,
} from "./vista.js";

const contentArea = document.getElementById("content-area");
const alertBox = document.getElementById("alert-box");
const tabs = document.querySelectorAll(".tab-btn");
const loginPanel = document.getElementById("login-panel");
const appPanel = document.getElementById("app-panel");
const loginForm = document.getElementById("login-form");
const loginError = document.getElementById("login-error");
const logoutButton = document.getElementById("logout-btn");
const accountsButton = document.getElementById("accounts-button");

// Guarda la pestaña activa y el registro que se está editando.
let currentTab = "clientes";
let editingItemId = null;
let cachedItems = [];
let filterReferences = { clientes: [], empleados: [], servicios: [] };
let activeFilters = {
  clientes: {},
  empleados: {},
  servicios: {},
  ordenes: {},
};

function showLogin() {
  loginPanel.classList.remove("hidden");
  appPanel.classList.add("hidden");
  logoutButton.classList.add("hidden");
  accountsButton.classList.add("hidden");
  loginError.classList.add("hidden");
}

function showApp() {
  const role = getRole();
  if (role !== "administrador" && role !== "empleado") {
    setToken(null);
    setRole(null);
    showLogin();
    loginError.textContent = "Solo pueden acceder el administrador y los empleados.";
    loginError.classList.remove("hidden");
    return;
  }

  loginPanel.classList.add("hidden");
  appPanel.classList.remove("hidden");
  logoutButton.classList.remove("hidden");
  accountsButton.classList.toggle("hidden", role !== "administrador");

  tabs.forEach((button) => {
    button.classList.toggle("hidden", role !== "administrador" && button.dataset.tab !== "ordenes");
  });

  if (role !== "administrador") {
    currentTab = "ordenes";
  }
  loadTab(currentTab);
}

async function loadAccounts() {
  contentArea.innerHTML = `<p class="text-slate-500">Cargando cuentas...</p>`;
  try {
    const [users, employees] = await Promise.all([
      apiRequest("/api/auth/auth/users"),
      apiRequest(getCollectionPath("empleados")),
    ]);
    const employeeUsers = users.filter((user) => user.rol === "empleado");
    const linkedEmployeeIds = new Set(employeeUsers.map((user) => user.empleado_id));
    const availableEmployees = employees.filter((employee) => !linkedEmployeeIds.has(employee.id));

    contentArea.innerHTML = `
      <h2 class="text-lg font-semibold mb-4">Cuentas de empleados</h2>
      <form data-auth-action="create-employee" class="mb-6 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
        <label class="text-sm font-medium">Empleado
          <select name="empleado_id" required class="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2">
            <option value="">Selecciona un empleado</option>
            ${availableEmployees.map((employee) => `<option value="${employee.id}">${escapeHtml(employee.nombre)} (#${employee.id})</option>`).join("")}
          </select>
        </label>
        <label class="text-sm font-medium">Nombre de usuario (correo)
          <input name="email" type="email" required placeholder="usuario@correo.com" class="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2" />
        </label>
        <label class="text-sm font-medium">Contraseña inicial
          <input name="password" type="password" minlength="8" required class="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2" />
        </label>
        <button class="bg-emerald-700 text-white px-4 py-2 rounded-lg font-medium">Crear acceso</button>
      </form>
      ${availableEmployees.length ? "" : `<p class="mb-4 text-sm text-slate-600">Todos los empleados ya tienen una cuenta.</p>`}
      <h3 class="font-semibold mb-3">Cambiar contraseñas</h3>
      ${employeeUsers.length ? employeeUsers.map((user) => `
        <form data-auth-action="change-password" data-user-id="${user.id}" class="mb-3 grid grid-cols-1 md:grid-cols-3 gap-3 items-end rounded-lg border border-slate-200 p-3">
          <p class="text-sm">${escapeHtml(user.nombre)} — ${escapeHtml(user.email)} (empleado #${user.empleado_id})</p>
          <label class="text-sm font-medium">Nueva contraseña
            <input name="password" type="password" minlength="8" required class="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2" />
          </label>
          <button class="bg-slate-700 text-white px-4 py-2 rounded-lg font-medium">Guardar contraseña</button>
        </form>
      `).join("") : `<p class="text-sm text-slate-600">Aún no hay cuentas de empleados.</p>`}
    `;
  } catch (error) {
    contentArea.innerHTML = `<p class="text-red-600">No se pudieron cargar las cuentas: ${escapeHtml(error.message)}</p>`;
  }
}

// Muestra mensajes temporales de éxito o error.
function showAlert(message, isError = false) {
  alertBox.textContent = message;
  alertBox.className = `mb-4 p-3 rounded-lg text-sm font-medium ${
    isError
      ? "bg-red-100 text-red-800 border border-red-300"
      : "bg-emerald-100 text-emerald-800 border border-emerald-300"
  }`;
  alertBox.classList.remove("hidden");
  setTimeout(() => alertBox.classList.add("hidden"), 4500);
}

// funcion para actualizar los resultados filtrados
function updateFilteredResults() {
  refreshFilteredResults(
    currentTab,
    cachedItems,
    filterReferences,
    activeFilters,
    contentArea
  );
}

function updateOrderTotalPreview(form) {
  const preview = form.querySelector("[data-order-total-preview]");
  if (!preview) {
    return;
  }
  const total = [...form.querySelectorAll("[data-service-selection]:checked")]
    .reduce((sum, checkbox) => sum + Number(checkbox.dataset.price || 0), 0);
  preview.textContent = total.toFixed(2);
}

// Cambia de pestaña y carga los datos correspondientes.
async function loadTab(tab) {
  currentTab = tab;
  const isAdministrator = getRole() === "administrador";
  tabs.forEach((button) => {
    const active = button.dataset.tab === tab;
    button.className = `tab-btn px-4 py-2 rounded-lg font-medium text-sm ${
      active
        ? "bg-emerald-700 text-white"
        : "bg-white text-slate-700 hover:bg-slate-200"
    }`;
    button.classList.toggle(
      "hidden",
      !isAdministrator && button.dataset.tab !== "ordenes"
    );
  });

  contentArea.innerHTML = `<p class="text-slate-500 text-sm">Cargando ${escapeHtml(TITLES[tab])}...</p>`;

  try {
    const items = await apiRequest(getCollectionPath(tab));
    const references = tab === "ordenes" && isAdministrator
      ? await loadOrderOptions()
      : { clientes: [], empleados: [], servicios: [] };
    cachedItems = items;
    filterReferences = references;
    const itemBeingEdited = Array.isArray(items)
      ? items.find((item) => String(item.id) === String(editingItemId))
      : null;

    contentArea.innerHTML = `
      <div class="flex items-center justify-between mb-4">
        <h2 class="text-lg font-semibold">${escapeHtml(TITLES[tab])}</h2>
        <button data-action="refresh" class="bg-slate-100 hover:bg-slate-200 text-slate-700 px-3 py-1.5 rounded-lg text-sm">
          Actualizar
        </button>
      </div>
      ${isAdministrator
        ? renderFilters(tab, items, references, activeFilters)
        : `<div class="mt-3">${renderTable(tab, items, references)}</div>`}
      ${
        itemBeingEdited && getRole() === "empleado" && tab === "ordenes"
          ? renderEmployeeOrderForm(itemBeingEdited)
          : getRole() === "administrador" && itemBeingEdited
            ? renderForm(tab, "edit", itemBeingEdited, references)
            : ""
      }
      ${getRole() === "administrador" ? renderForm(tab, "create", null, references) : ""}
    `;
    contentArea.querySelectorAll("form[data-form-kind]").forEach(updateOrderTotalPreview);
    updateFilteredResults();
  } catch (error) {
    contentArea.innerHTML = `
      <div class="flex items-center justify-between mb-4">
        <h2 class="text-lg font-semibold">${escapeHtml(TITLES[tab])}</h2>
        <button data-action="refresh" class="bg-slate-100 hover:bg-slate-200 text-slate-700 px-3 py-1.5 rounded-lg text-sm">
          Reintentar
        </button>
      </div>
      <p class="text-red-600 text-sm">No se pudo cargar ${escapeHtml(TITLES[tab])}: ${escapeHtml(error.message)}</p>
    `;
    showAlert(error.message, true);
  }
}

contentArea.addEventListener("submit", async (event) => {
  const form = event.target.closest("form[data-auth-action]");
  if (!form) {
    return;
  }
  event.preventDefault();
  const formData = new FormData(form);
  try {
    if (form.dataset.authAction === "create-employee") {
      await apiRequest("/api/auth/auth/users/employee", {
        method: "POST",
        body: JSON.stringify({
          email: formData.get("email"),
          password: formData.get("password"),
          empleado_id: Number(formData.get("empleado_id")),
        }),
      });
      showAlert("Acceso de empleado creado");
    } else {
      await apiRequest(`/api/auth/auth/users/${form.dataset.userId}/password`, {
        method: "PATCH",
        body: JSON.stringify({ password: formData.get("password") }),
      });
      showAlert("Contraseña de empleado cambiada");
    }
    await loadAccounts();
  } catch (error) {
    showAlert(`No se pudo guardar: ${error.message}`, true);
  }
});

contentArea.addEventListener("submit", async (event) => {
  const form = event.target.closest("form[data-form-kind]");
  if (!form) {
    return;
  }
  event.preventDefault();

  try {
    if (
      currentTab === "ordenes"
      && form.querySelector('input[name="servicio_ids"]')
      && !form.querySelector('input[name="servicio_ids"]:checked')
    ) {
      showAlert("Selecciona al menos un servicio para la orden.", true);
      return;
    }
    const payload = formToPayload(form, currentTab);
    if (form.dataset.formKind === "edit") {
      await apiRequest(getItemPath(currentTab, form.dataset.itemId), {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      editingItemId = null;
      showAlert("Cambios guardados");
    } else {
      await apiRequest(getCollectionPath(currentTab), {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showAlert("Registro creado");
    }
    await loadTab(currentTab);
  } catch (error) {
    showAlert(`No se pudo guardar: ${error.message}`, true);
  }
});

// Actualiza los resultados cuando cambia un filtro.
contentArea.addEventListener("change", (event) => {
  if (event.target.matches("[data-service-selection]")) {
    updateOrderTotalPreview(event.target.form);
  }
  const filterKey = event.target.dataset.filterKey;
  if (filterKey) {
    activeFilters[currentTab][filterKey] = event.target.value;
    updateFilteredResults();
  }
});

// Gestiona los botones de filtros, edición y eliminación.
contentArea.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) {
    return;
  }

  const { action, id } = button.dataset;
  try {
    if (action === "clear-filters") {
      activeFilters[currentTab] = {};
      contentArea.querySelectorAll("[data-filter-key]").forEach((control) => {
        control.value = "";
      });
      updateFilteredResults();
    } else if (action === "refresh") {
      await loadTab(currentTab);
    } else if (action === "edit") {
      editingItemId = id;
      await loadTab(currentTab);
    } else if (action === "cancel-edit") {
      editingItemId = null;
      await loadTab(currentTab);
    } else if (action === "delete") {
      if (!window.confirm(`¿Eliminar el registro ${id}?`)) {
        return;
      }
      await apiRequest(getItemPath(currentTab, id), { method: "DELETE" });
      if (String(editingItemId) === String(id)) {
        editingItemId = null;
      }
      showAlert("Registro eliminado");
      await loadTab(currentTab);
    }
  } catch (error) {
    showAlert(`Error en ${TITLES[currentTab]}: ${error.message}`, true);
  }
});

// Cambia la pestaña activa al pulsar una opción.
tabs.forEach((button) => {
  button.addEventListener("click", () => {
    editingItemId = null;
    loadTab(button.dataset.tab);
  });
});

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(loginForm);
  loginError.classList.add("hidden");
  try {
    await login(formData.get("email"), formData.get("password"));
    showApp();
  } catch (error) {
    loginError.textContent = error.message;
    loginError.classList.remove("hidden");
  }
});

logoutButton.addEventListener("click", () => {
  setToken(null);
  setRole(null);
  showLogin();
});

accountsButton.addEventListener("click", loadAccounts);

window.localStorage.removeItem("jardineria_user");

if (getToken()) {
  showApp();
} else {
  showLogin();
}

import { COLUMN_LABELS, FORM_FIELDS, HTML_ESCAPES, TITLES } from "./config.js";
import { getRole } from "./api.js";

// Escapa texto antes de insertarlo en una plantilla HTML.
export function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => HTML_ESCAPES[character]);
}

// Devuelve una fecha de mañana a las 10 para usar como valor inicial.
function getTomorrowAtTen() {
  const date = new Date();
  date.setDate(date.getDate() + 1);
  date.setHours(10, 0, 0, 0);
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T10:00`;
}

// Convierte clientes, empleados o servicios en opciones para un select.
export function getRelationOptions(field, references) {
  if (field.optionsFor === "clientes") {
    return references.clientes.map((cliente) => ({
      value: cliente.id,
      label: `${cliente.nombre} · ${cliente.email || cliente.telefono || "Cliente"}`,
    }));
  }
  if (field.optionsFor === "empleados") {
    return references.empleados.map((empleado) => ({
      value: empleado.id,
      label: `${empleado.nombre} · ${empleado.cargo}`,
    }));
  }
  if (field.optionsFor === "servicios") {
    return references.servicios.map((servicio) => ({
      value: servicio.id,
      label: `${servicio.nombre} · precio ${Number(servicio.precio_base).toFixed(2)}`,
      name: servicio.nombre,
      price: servicio.precio_base,
    }));
  }
  return field.options || [];
}

// Busca el nombre asociado a un ID para mostrarlo en lugar del número.
function getOptionLabel(reference, id, type) {
  if (id === null || id === undefined) {
    return type === "empleados" ? "Sin asignar" : "—";
  }
  const collection = type === "clientes"
    ? reference.clientes
    : type === "empleados"
      ? reference.empleados
      : reference.servicios;
  const item = collection.find((entry) => String(entry.id) === String(id));
  if (!item) {
    if (!collection.length) {
      const labels = {
        clientes: "Cliente",
        empleados: "Empleado",
        servicios: "Servicio",
      };
      return labels[type];
    }
    // Puede pasar si el registro relacionado fue eliminado.
    return "No disponible";
  }
  if (type === "clientes") {
    return `${item.nombre} · ${item.email || item.telefono || "Cliente"}`;
  }
  if (type === "empleados") {
    return `${item.nombre} · ${item.cargo}`;
  }
  return `${item.nombre} · ${Number(item.precio_base).toFixed(2)}`;
}

// Da formato a valores especiales antes de mostrarlos en la tabla.
function getCellValue(tab, field, value, references, item) {
  const relationTypes = {
    cliente_id: "clientes",
    empleado_ids: "empleados",
    servicio_ids: "servicios",
  };
  if (
    tab === "ordenes"
    && Object.prototype.hasOwnProperty.call(relationTypes, field)
  ) {
    const displayedValue = item.display?.[field];
    if (displayedValue) {
      return Array.isArray(displayedValue)
        ? displayedValue.join(", ")
        : displayedValue;
    }
    const type = relationTypes[field];
    const ids = Array.isArray(value) ? value : [value];
    if (field === "servicio_ids" && Array.isArray(item.servicios)) {
      const historicalPrices = new Map(
        item.servicios.map((service) => [
          String(service.servicio_id),
          service.precio_unitario,
        ])
      );
      return ids.map((id) => {
        const service = references.servicios.find(
          (entry) => String(entry.id) === String(id)
        );
        const name = service?.nombre || "No disponible";
        const price = historicalPrices.get(String(id));
        return price === null || price === undefined
          ? name
          : `${name} · precio ${Number(price).toFixed(2)}`;
      }).join(", ");
    }
    const labels = ids.map((id) => getOptionLabel(references, id, type));
    return labels.length ? labels.join(", ") : (type === "empleados" ? "Sin asignar" : "—");
  }
  if (typeof value === "boolean") {
    return value ? "Activo" : "Inactivo";
  }
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  // Mejora la lectura de fechas y precios.
  if (field === "fecha_programada" || field === "creada_en") {
    return String(value).replace("T", " ");
  }
  if (field === "precio_base" || field === "total") {
    return Number(value).toFixed(2);
  }
  return typeof value === "object" ? JSON.stringify(value) : value;
}

// Construye una tabla con las columnas que vienen en los registros de la API.
export function renderTable(tab, items, references) {
  if (!Array.isArray(items) || items.length === 0) {
    return `<p class="text-slate-500 text-sm">No hay registros para mostrar.</p>`;
  }

  // Usa las claves del primer registro para formar encabezados y celdas.
  const isAdmin = getRole() === "administrador";
  const isEmployee = getRole() === "empleado";
  const fields = Object.keys(items[0]).filter(
    (field) =>
      field !== "display" &&
      !(tab === "ordenes" && ["empleado_id", "servicio_id", "servicios"].includes(field)) &&
      !(isEmployee && tab === "ordenes" && field === "id")
  );
  const canEdit = isAdmin || (getRole() === "empleado" && tab === "ordenes");
  const canDelete = isAdmin;
  const rows = items
    .map((item) => {
      const cells = fields
        .map((field) => {
          const value = getCellValue(tab, field, item[field], references, item);
          return `<td class="py-2 px-3">${escapeHtml(value)}</td>`;
        })
        .join("");
      return `
        <tr class="border-b hover:bg-slate-50">
          ${cells}
          ${canEdit || canDelete ? `<td class="py-2 px-3 whitespace-nowrap">
            ${canEdit ? `<button data-action="edit" data-id="${escapeHtml(item.id)}" class="mr-2 inline-flex items-center rounded-md bg-cyan-700 px-3 py-1.5 font-medium text-white transition-colors hover:bg-cyan-800 focus:outline-none focus:ring-2 focus:ring-cyan-500 focus:ring-offset-1">
              Editar
            </button>` : ""}
            ${canDelete ? `
              <button data-action="delete" data-id="${escapeHtml(item.id)}" class="inline-flex items-center rounded-md bg-red-700 px-3 py-1.5 font-medium text-white transition-colors hover:bg-red-800 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-1">
                Eliminar
              </button>
            ` : ""}
          </td>` : ""}
        </tr>
      `;
    })
    .join("");

  return `
    <div class="overflow-x-auto">
      <table class="w-full text-left border-collapse text-sm">
        <thead>
          <tr class="border-b bg-slate-50 text-slate-600">
            ${fields.map((field) => `<th class="py-2 px-3 font-semibold">${escapeHtml(COLUMN_LABELS[field] || field)}</th>`).join("")}
            ${canEdit || canDelete ? '<th class="py-2 px-3 font-semibold">Acciones</th>' : ""}
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

export function renderEmployeeOrderForm(order) {
  const statusField = FORM_FIELDS.ordenes.find((field) => field.name === "estado");
  const statusOptions = [...statusField.options];
  if (
    order.estado
    && !statusOptions.some((option) => String(option.value) === String(order.estado))
  ) {
    statusOptions.unshift({ value: order.estado, label: order.estado });
  }
  const statusSelect = statusOptions
    .map((option) => {
      const selected = String(option.value) === String(order.estado) ? " selected" : "";
      return `<option value="${escapeHtml(option.value)}"${selected}>${escapeHtml(option.label)}</option>`;
    })
    .join("");

  return `
    <section class="mt-6 pt-5 border-t border-slate-200">
      <h3 class="text-base font-semibold text-slate-800 mb-2">Editar orden</h3>
      <p class="mb-4 text-sm text-slate-600">Puedes cambiar el estado, la fecha y las notas. El total se determina automáticamente por los servicios seleccionados.</p>
      <form data-form-kind="edit" data-item-id="${escapeHtml(order.id)}">
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label for="employee-edit-fecha" class="block text-sm font-medium text-slate-700">
            <span class="block mb-1">Fecha y hora programada</span>
            <input id="employee-edit-fecha" name="fecha_programada" type="datetime-local" required value="${escapeHtml(String(order.fecha_programada || "").slice(0, 16))}" class="w-full border border-slate-300 rounded-lg px-3 py-2" />
          </label>
          <label for="employee-edit-estado" class="block text-sm font-medium text-slate-700">
            <span class="block mb-1">Estado</span>
            <select id="employee-edit-estado" name="estado" class="w-full border border-slate-300 rounded-lg px-3 py-2">${statusSelect}</select>
          </label>
          <label for="employee-edit-notas" class="block text-sm font-medium text-slate-700">
            <span class="block mb-1">Notas</span>
            <textarea id="employee-edit-notas" name="notas" maxlength="300" rows="3" class="w-full border border-slate-300 rounded-lg px-3 py-2">${escapeHtml(order.notas || "")}</textarea>
          </label>
        </div>
        <div class="mt-4 flex justify-end gap-2">
          <button type="button" data-action="cancel-edit" class="bg-slate-100 hover:bg-slate-200 text-slate-700 px-4 py-2 rounded-lg text-sm">Cancelar</button>
          <button type="submit" class="bg-blue-700 hover:bg-blue-800 text-white px-4 py-2 rounded-lg text-sm font-medium">Guardar cambios</button>
        </div>
      </form>
    </section>
  `;
}

// Dibuja un select con opciones fijas o con registros relacionados.
function renderSelect(field, value, references, inputId) {
  const options = field.optionsFor
    ? getRelationOptions(field, references)
    : field.options;
  const emptyLabel = field.optionsFor === "empleados"
    ? "Sin asignar"
    : "Selecciona una opción";
  const selectedValue = value === null || value === undefined ? "" : String(value);
  const entries = [
    `<option value="">${emptyLabel}</option>`,
    ...options.map((option) => {
      const optionValue = String(option.value);
      const selected = optionValue === selectedValue ? " selected" : "";
      return `<option value="${escapeHtml(optionValue)}"${selected}>${escapeHtml(option.label)}</option>`;
    }),
  ];
  return `<select id="${inputId}" name="${field.name}" class="w-full border border-slate-300 rounded-lg px-3 py-2" ${field.required ? "required" : ""}>${entries.join("")}</select>`;
}

function renderCheckboxGroup(field, value, references, inputId, item) {
  const options = getRelationOptions(field, references);
  const selectedValues = new Set(
    (Array.isArray(value) ? value : []).map(String)
  );
  const savedPrices = new Map(
    (item?.servicios || []).map((service) => [
      String(service.servicio_id),
      service.precio_unitario,
    ])
  );

  const choices = options.map((option, index) => {
    const optionValue = String(option.value);
    const selected = selectedValues.has(optionValue) ? " checked" : "";
    const checkboxId = `${inputId}-${index}`;
    const price = field.optionsFor === "servicios"
      ? savedPrices.get(optionValue) ?? option.price
      : null;
    const optionLabel = field.optionsFor === "servicios"
      ? `${option.name} · precio ${Number(price ?? 0).toFixed(2)}`
      : option.label;
    const serviceAttributes = field.optionsFor === "servicios"
      ? `data-service-selection="true" data-price="${escapeHtml(price ?? 0)}"`
      : "";
    return `
      <label for="${checkboxId}" class="flex items-center gap-2 rounded-md border border-slate-200 bg-white px-3 py-2 text-sm">
        <input id="${checkboxId}" name="${field.name}" type="checkbox" value="${escapeHtml(optionValue)}"${selected} ${serviceAttributes} class="rounded border-slate-300 text-emerald-700" />
        <span>${escapeHtml(optionLabel)}</span>
      </label>
    `;
  });
  const emptyMessage = field.optionsFor === "empleados"
    ? "No hay empleados registrados."
    : "No hay servicios registrados.";

  return `
    <fieldset class="block text-sm font-medium text-slate-700">
      <legend class="mb-1">${escapeHtml(field.label)}</legend>
      <div class="grid grid-cols-1 gap-2">${choices.join("") || `<p class="text-slate-500">${emptyMessage}</p>`}</div>
    </fieldset>
  `;
}

// Elige entre input, textarea o select según la configuración del campo.
function renderField(tab, field, item, references, formKind) {
  const inputId = `${formKind}-${field.name}`;
// Al editar usa el valor guardado; al crear, el valor inicial configurado.
  let value = item && Object.prototype.hasOwnProperty.call(item, field.name)
    ? item[field.name]
    : field.defaultValue;
  if (field.defaultValue === "tomorrow" && value === "tomorrow") {
    value = getTomorrowAtTen();
  }

  let control;
  if (field.type === "checkbox-group") {
    return renderCheckboxGroup(field, value, references, inputId, item);
  } else if (field.type === "select") {
    control = renderSelect(field, value, references, inputId);
  } else if (field.type === "textarea") {
    control = `<textarea id="${inputId}" name="${field.name}" rows="3" class="w-full border border-slate-300 rounded-lg px-3 py-2">${escapeHtml(value ?? "")}</textarea>`;
  } else {
    const attributes = [
      `id="${inputId}"`,
      `name="${field.name}"`,
      `type="${field.type}"`,
      `class="w-full border border-slate-300 rounded-lg px-3 py-2"`,
      field.required ? "required" : "",
      field.min ? `min="${field.min}"` : "",
      field.step ? `step="${field.step}"` : "",
      field.placeholder ? `placeholder="${escapeHtml(field.placeholder)}"` : "",
      value !== null && value !== undefined ? `value="${escapeHtml(value)}"` : "",
    ].filter(Boolean);
    control = `<input ${attributes.join(" ")} />`;
  }

  return `
    <label for="${inputId}" class="block text-sm font-medium text-slate-700">
      <span class="block mb-1">${escapeHtml(field.label)}</span>
      ${control}
    </label>
  `;
}

// Arma el formulario completo para crear un registro o editar uno existente.
export function renderForm(tab, formKind, item, references) {
  const isEditing = formKind === "edit";
  const fields = FORM_FIELDS[tab].filter(
    (field) => !(isEditing && tab === "ordenes" && field.name === "cliente_id")
  );
  const controls = fields
    .map((field) => renderField(tab, field, item, references, formKind))
    .join("");
  const clientMessage = isEditing && tab === "ordenes"
    ? `<p class="mb-4 text-sm text-slate-600">Cliente asociado: ${escapeHtml(getOptionLabel(references, item.cliente_id, "clientes"))}. El servicio de órdenes no permite cambiar el cliente.</p>`
    : "";
  const orderHint = !isEditing && tab === "ordenes" &&
    (!references.clientes.length || !references.servicios.length)
    ? `<p class="mb-4 text-sm text-amber-700">Crea primero al menos un cliente y un servicio para poder registrar una orden.</p>`
    : "";
  const title = isEditing
    ? `Editar ${TITLES[tab].toLowerCase()} #${item.id}`
    : `Crear ${TITLES[tab].toLowerCase()}`;
  const orderTotalPreview = tab === "ordenes"
    ? `<p class="mt-4 text-sm font-semibold text-slate-700">Total calculado: <span data-order-total-preview>${Number(item?.total || 0).toFixed(2)}</span></p>`
    : "";

  return `
    <section class="mt-6 pt-5 border-t border-slate-200">
      <h3 class="text-base font-semibold text-slate-800 mb-4">${escapeHtml(title)}</h3>
      ${clientMessage}
      ${orderHint}
      <form data-form-kind="${formKind}" ${isEditing ? `data-item-id="${escapeHtml(item.id)}"` : ""}>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">${controls}</div>
        ${orderTotalPreview}
        <div class="mt-4 flex justify-end gap-2">
          ${
            isEditing
              ? `<button type="button" data-action="cancel-edit" class="bg-slate-100 hover:bg-slate-200 text-slate-700 px-4 py-2 rounded-lg text-sm">Cancelar</button>`
              : ""
          }
          <button type="submit" class="${isEditing ? "bg-blue-700 hover:bg-blue-800" : "bg-emerald-700 hover:bg-emerald-800"} text-white px-4 py-2 rounded-lg text-sm font-medium">
            ${isEditing ? "Guardar cambios" : "Crear registro"}
          </button>
        </div>
      </form>
    </section>
  `;
}

// Convierte el formulario a un objeto listo para enviarse a la API.
export function formToPayload(form, tab) {
  const data = new FormData(form);
  return Object.fromEntries(
    FORM_FIELDS[tab]
      .filter(
        (field) =>
          data.has(field.name)
          || (
            field.type === "checkbox-group"
            && form.querySelector(`[name="${field.name}"]`)
          )
      )
      .map((field) => {
        if (field.valueType === "id-list") {
          return [field.name, data.getAll(field.name).map(Number)];
        }
        const rawValue = data.get(field.name);
        // Convierte los valores de texto del navegador a sus tipos correctos.
        if (field.valueType === "boolean") {
          return [field.name, rawValue === "true"];
        }
        if (field.valueType === "id" || field.type === "number") {
          return [field.name, rawValue === "" ? null : Number(rawValue)];
        }
        return [field.name, rawValue === "" ? null : rawValue];
      })
  );
}


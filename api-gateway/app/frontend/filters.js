import { FILTER_FIELDS, TITLES } from "./config.js";
import { escapeHtml, getRelationOptions, renderTable } from "./vista.js";

// opciones de los filtros y se conecta para las ordenes.
function getFilterOptions(field, items, references) {
  if (field.optionsFor) {
    const options = getRelationOptions(field, references);
    if (field.optionsFor === "empleados") {
      return [{ value: "none", label: "Sin empleado asignado" }, ...options];
    }
    return options;
  }
  if (field.valueType === "boolean") {
    return [
      { value: "true", label: "Activo" },
      { value: "false", label: "Inactivo" },
    ];
  }
  return [...new Set(
    items
      .map((item) => item[field.key])
      .filter((value) => value !== null && value !== undefined && value !== "")
      .map(String)
  )]
    .sort((left, right) => left.localeCompare(right, "es"))
    .map((value) => ({ value, label: value }));
}

// Convierte un valor del registro al mismo formato que usa el select.
function getFilterValue(item, field) {
  const value = item[field.key];
  if (field.isMulti) {
    return Array.isArray(value) ? value.map(String) : [];
  }
  if (field.optionsFor === "empleados" && (value === null || value === undefined)) {
    return "none";
  }
  return value === null || value === undefined ? "" : String(value);
}

function matchesFilter(item, field, selectedValue) {
  if (!selectedValue) {
    return true;
  }
  const value = getFilterValue(item, field);
  if (field.optionsFor === "empleados" && selectedValue === "none") {
    return value === "none" || (Array.isArray(value) && value.length === 0);
  }
  if (Array.isArray(value)) {
    return value.includes(selectedValue);
  }
  return value === selectedValue;
}

// Conserva un registro solo si coincide con todos los filtros seleccionados.
function filterItems(tab, items, activeFilters) {
  const filters = activeFilters[tab];
  return items.filter((item) =>
    FILTER_FIELDS[tab].every((field) => {
      const selectedValue = filters[field.key];
      return matchesFilter(item, field, selectedValue);
    })
  );
}

// Crea el select de un filtro y conserva la selección actual si sigue disponible.
function renderFilterSelect(tab, field, items, references, activeFilters) {
  const options = getFilterOptions(field, items, references);
  const selectedValue = activeFilters[tab][field.key] || "";
  if (
    selectedValue &&
    !options.some((option) => String(option.value) === selectedValue)
  ) {
    activeFilters[tab][field.key] = "";
  }
  // La primera opción permite ver todos los registros sin aplicar filtro.
  const choices = [
    { value: "", label: `Todos: ${field.label.toLowerCase()}` },
    ...options,
  ];
  return `
    <label class="block text-sm font-medium text-slate-700">
      <span class="block mb-1">${escapeHtml(field.label)}</span>
      <select data-filter-key="${field.key}" class="w-full border border-slate-300 rounded-lg px-3 py-2">
        ${choices.map((option) => {
          const value = String(option.value);
          const selected = value === activeFilters[tab][field.key] ? " selected" : "";
          return `<option value="${escapeHtml(value)}"${selected}>${escapeHtml(option.label)}</option>`;
        }).join("")}
      </select>
    </label>
  `;
}

// Dibuja todos los filtros configurados para la pestaña seleccionada.
export function renderFilters(tab, items, references, activeFilters) {
  const fields = FILTER_FIELDS[tab];
  const filters = fields
    .map((field) => renderFilterSelect(tab, field, items, references, activeFilters))
    .join("");
  return `
    <section class="mb-5 rounded-lg border border-slate-200 bg-slate-50 p-4">
      <div class="flex items-center justify-between mb-3">
        <h3 class="font-semibold text-slate-800">Filtrar ${TITLES[tab].toLowerCase()}</h3>
        <button data-action="clear-filters" class="text-sm text-blue-700 hover:underline">
          Limpiar filtros
        </button>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">${filters}</div>
      <p data-filter-summary class="mt-3 text-sm text-slate-600"></p>
      <div data-filtered-table class="mt-3"></div>
    </section>
  `;
}

// Vuelve a filtrar los datos y actualiza el resumen y la tabla en la página.
export function updateFilteredResults(tab, items, references, activeFilters, contentArea) {
  const summary = contentArea.querySelector("[data-filter-summary]");
  const table = contentArea.querySelector("[data-filtered-table]");
  if (!summary || !table) {
    return;
  }
  const filteredItems = filterItems(tab, items, activeFilters);
  summary.textContent = `Mostrando ${filteredItems.length} de ${items.length} ${TITLES[tab].toLowerCase()}`;
  // Si no hay coincidencias, muestra un mensaje en vez de una tabla vacía.
  table.innerHTML = filteredItems.length
    ? renderTable(tab, filteredItems, references)
    : `<p class="text-slate-500 text-sm">${items.length ? "No hay registros que coincidan con los filtros." : "No hay registros para mostrar."}</p>`;
}

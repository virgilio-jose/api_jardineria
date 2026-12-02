// Nombres que se muestran en la interfaz.
export const TITLES = {
  clientes: "Clientes",
  empleados: "Empleados",
  servicios: "Servicios",
  ordenes: "Órdenes",
};

export const COLUMN_LABELS = {
  id: "ID",
  nombre: "Nombre",
  telefono: "Teléfono",
  direccion: "Dirección",
  email: "Correo",
  activo: "Estado",
  cargo: "Cargo",
  estado: "Estado",
  descripcion: "Descripción",
  precio_base: "Precio base",
  cliente_id: "Cliente",
  empleado_id: "Empleado",
  servicio_id: "Servicio",
  empleado_ids: "Empleados asignados",
  servicio_ids: "Servicios",
  fecha_programada: "Fecha programada",
  total: "Total",
  notas: "Notas",
  creada_en: "Creada",
};

// Configura los filtros disponibles en cada módulo.
export const FILTER_FIELDS = {
  clientes: [
    { key: "nombre", label: "Cliente" },
    { key: "telefono", label: "Teléfono" },
    { key: "email", label: "Correo" },
    { key: "activo", label: "Estado", valueType: "boolean" },
  ],
  empleados: [
    { key: "nombre", label: "Empleado" },
    { key: "cargo", label: "Cargo" },
    { key: "estado", label: "Estado" },
  ],
  servicios: [
    { key: "nombre", label: "Servicio" },
    { key: "precio_base", label: "Precio base" },
    { key: "activo", label: "Estado", valueType: "boolean" },
  ],
  ordenes: [
    { key: "cliente_id", label: "Cliente", optionsFor: "clientes" },
    { key: "servicio_ids", label: "Servicios", optionsFor: "servicios", isMulti: true },
    { key: "empleado_ids", label: "Empleados", optionsFor: "empleados", isMulti: true },
    { key: "estado", label: "Estado" },
  ],
};

// Configura los campos y tipos usados en los formularios.
export const FORM_FIELDS = {
  clientes: [
    { name: "nombre", label: "Nombre", type: "text", required: true },
    { name: "telefono", label: "Teléfono", type: "tel" },
    { name: "direccion", label: "Dirección", type: "text" },
    { name: "email", label: "Correo electrónico", type: "email" },
    {
      name: "activo",
      label: "Estado",
      type: "select",
      valueType: "boolean",
      defaultValue: true,
      options: [
        { value: true, label: "Activo" },
        { value: false, label: "Inactivo" },
      ],
    },
  ],
  empleados: [
    { name: "nombre", label: "Nombre", type: "text", required: true },
    { name: "cargo", label: "Cargo", type: "text", required: true },
    { name: "telefono", label: "Teléfono", type: "tel" },
    {
      name: "estado",
      label: "Estado",
      type: "select",
      defaultValue: "Disponible",
      options: [
        { value: "Disponible", label: "Disponible" },
        { value: "Asignado", label: "Asignado" },
        { value: "Inactivo", label: "Inactivo" },
      ],
    },
  ],
  servicios: [
    { name: "nombre", label: "Nombre", type: "text", required: true },
    { name: "descripcion", label: "Descripción", type: "textarea" },
    {
      name: "precio_base",
      label: "Precio base",
      type: "number",
      required: true,
      min: "0",
      step: "0.01",
    },
    {
      name: "activo",
      label: "Estado",
      type: "select",
      valueType: "boolean",
      defaultValue: true,
      options: [
        { value: true, label: "Activo" },
        { value: false, label: "Inactivo" },
      ],
    },
  ],
  ordenes: [
    {
      name: "cliente_id",
      label: "Cliente",
      type: "select",
      valueType: "id",
      required: true,
      optionsFor: "clientes",
    },
    {
      name: "empleado_ids",
      label: "Empleados asignados (opcional)",
      type: "checkbox-group",
      valueType: "id-list",
      optionsFor: "empleados",
    },
    {
      name: "servicio_ids",
      label: "Servicios (selecciona uno o varios)",
      type: "checkbox-group",
      valueType: "id-list",
      minItems: 1,
      optionsFor: "servicios",
    },
    {
      name: "fecha_programada",
      label: "Fecha y hora programada",
      type: "datetime-local",
      required: true,
      defaultValue: "tomorrow",
    },
    {
      name: "estado",
      label: "Estado",
      type: "select",
      defaultValue: "Pendiente",
      options: [
        { value: "Pendiente", label: "Pendiente" },
        { value: "En progreso", label: "En progreso" },
        { value: "Completada", label: "Completada" },
        { value: "Cancelada", label: "Cancelada" },
      ],
    },
    { name: "notas", label: "Notas", type: "textarea" },
  ],
};

export const HTML_ESCAPES = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

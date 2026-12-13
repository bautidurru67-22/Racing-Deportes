// Solo valores PÚBLICOS. La anon key es pública por diseño; la seguridad la dan las políticas RLS (solo lectura).
// NUNCA poner acá la service_role key.
window.RD_CONFIG = {
  SUPABASE_URL: "https://xxezhcermghldofqpnsx.supabase.co",
  SUPABASE_ANON_KEY: "",   // <- pegar la anon key (Project Settings > API). Vacío = la app muestra el aviso de configuración.
  HISTORICAL_YEAR: 2026
};

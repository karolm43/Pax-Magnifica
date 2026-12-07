/**
 * Adres tematu Zasad z zachowanym kontekstem przeglądarki.
 *
 * Przeglądarka jest otwierana z gry jako `/rules?from=game&game=<id>`; oba parametry
 * muszą przetrwać nawigację w obrębie ekranu (indeks, `Internal_Link`), inaczej powrót
 * do gry oraz zbiór treści (PAX 1.0 vs oficjalny) gubią się w połowie czytania.
 */

/**
 * Buduje ścieżkę `/rules/<slug>` z parametrami `from` i `game` bieżącego adresu.
 *
 * @param slug temat docelowy (np. `C_relics`).
 * @param searchParams parametry bieżącej trasy (`useSearchParams`).
 * @returns adres docelowy z zachowanym kontekstem powrotu i grą, albo samą ścieżką,
 *   gdy kontekstu nie ma (wejście z menu głównego).
 */
export function topicHref(slug: string, searchParams: URLSearchParams): string {
  const params = new URLSearchParams();
  const from = searchParams.get("from");
  const game = searchParams.get("game");
  if (from) params.set("from", from);
  if (game) params.set("game", game);
  const query = params.toString();
  return `/rules/${encodeURIComponent(slug)}${query ? `?${query}` : ""}`;
}

/**
 * The typed API client of the live trailer captures (T-0250). It talks to the isolated e2e
 * backend (`scripts/e2e_server.py`, port 8100) - never to the user's game on :8000.
 *
 * The game state is a large document with many optional sections; only the fields the fixtures
 * touch are typed. Everything else rides along untouched (`Json`), which keeps both the fixture
 * code and the God-Mode round trip honest.
 */
export type Json = Record<string, unknown>;

export type FactionInfo = { id: string; name: string };

export type PlayerState = Json & {
  faction?: string;
  home_position?: string;
  leader_states?: Record<string, string>;
  strategy_cards?: number[];
  tactical_cc?: number;
  fleet_cc?: number;
  trade_goods?: number;
};

export type SystemState = Json & {
  position?: string;
  system_id?: string;
  space_units?: Record<string, Record<string, number>>;
  planet_units?: Record<string, Record<string, Record<string, number>>>;
  planet_owners?: Record<string, string>;
  added_planets?: string[];
};

export type GameState = {
  players: Record<string, PlayerState>;
  systems: Record<string, SystemState>;
};

export type StateEnvelope = { state: GameState };

export type MapTile = { position: string; system_id: string; planets: string[] };
export type MapEdge = { a: string; b: string; kind: string };
export type MapView = { tiles: MapTile[]; edges: MapEdge[] };

export type Offer = {
  id: string;
  name: string;
  label: string;
  mandatory: boolean;
};

type OffersResponse = { offers: Offer[] };

export class Api {
  constructor(private readonly base: string) {}

  get<T>(path: string): Promise<T> {
    return this.request<T>("GET", path);
  }

  post<T>(path: string, body: unknown = {}): Promise<T> {
    return this.request<T>("POST", path, body);
  }

  put<T>(path: string, body: unknown): Promise<T> {
    return this.request<T>("PUT", path, body);
  }

  private async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const response = await fetch(`${this.base}${path}`, {
      method,
      headers: body === undefined ? undefined : { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const text = await response.text();
    if (!response.ok) throw new Error(`${method} ${path} -> ${response.status}: ${text}`);
    // `fetch` returns `any` JSON; the caller names the shape it expects.
    return (text ? JSON.parse(text) : null) as T;
  }

  async factions(): Promise<FactionInfo[]> {
    return this.get<FactionInfo[]>("/factions");
  }

  async state(): Promise<GameState> {
    return (await this.get<StateEnvelope>("/state")).state;
  }

  async offers(playerId: string): Promise<Offer[]> {
    return (await this.get<OffersResponse>(`/offers?player_id=${encodeURIComponent(playerId)}`))
      .offers;
  }
}

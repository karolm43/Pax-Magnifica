/**
 * /dev - one menu of every animation preview (T-0157). No address to remember: every faction
 * animation, every faction-unit view and every battle scene is one click away, and each preview
 * page links back here.
 *
 * The entries are the lists exported by the preview pages themselves (`UNIT_VIEWS`,
 * `SCENE_VIEWS`), so a new view shows up here without a second list to maintain;
 * `DevIndexPage.test.tsx` fails when a view or scene comparison is missing from them.
 *
 * Dev-only: the route lives in the `devRoutes` block of `main.tsx`; the shipped bundle has no
 * `/dev*` routes at all.
 */
import { Link } from "react-router-dom";
import cx from "clsx";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import { UNIT_VIEWS, type UnitView } from "./DevUnitHardwarePage";
import { SCENE_VIEWS, type SceneView } from "./DevSceneFxPage";
import styles from "./DevIndexPage.module.css";

/** `/path?key=value...` - the params of a preview, in the order the page documents them. */
function previewHref(path: string, params: [string, string][]): string {
  const query = new URLSearchParams(params).toString();
  return query ? `${path}?${query}` : path;
}

const unitsHref = (id: string, params: [string, string][] = []) =>
  previewHref("/dev/units", [["view", id], ...params]);

const sceneHref = (id: string, roll?: "own") =>
  previewHref("/dev/scene-fx", [["show", id], ...(roll ? [["roll", roll] as [string, string]] : [])]);

/** Version chips are the same links for every view that has a card version. */
type Version = "1" | "2";
const VERSIONS: Version[] = ["1", "2"];
const versionLabel = (version: Version) => (version === "1" ? "I" : "II");

function UnitCard({ view }: { view: UnitView }) {
  return (
    <article className={styles.card} data-view={view.id}>
      <Link to={unitsHref(view.id)} className={styles.head}>
        <span className={styles.label}>{view.label}</span>
        <code className={styles.id}>view={view.id}</code>
      </Link>
      <div className={styles.chips}>
        {view.version &&
          VERSIONS.map((version) => (
            <Link
              key={`version-${version}`}
              to={unitsHref(view.id, [["version", version]])}
              className={styles.chip}
              aria-label={`${view.label}, version ${versionLabel(version)}`}
            >
              {versionLabel(version)}
            </Link>
          ))}
        {view.entry &&
          (view.version ? VERSIONS : ([null] as (Version | null)[])).map((version) => (
            <Link
              key={`entry-${version ?? "any"}`}
              to={unitsHref(view.id, [
                ...(version ? ([["version", version]] as [string, string][]) : []),
                ["entry", "1"],
              ])}
              className={styles.chip}
              aria-label={`${view.label}, entrance${version ? ` ${versionLabel(version)}` : ""}`}
            >
              Entrance{version ? ` ${versionLabel(version)}` : ""}
            </Link>
          ))}
        {view.afb && (
          <Link
            to={unitsHref(view.id, [["afb", "1"]])}
            className={styles.chip}
            aria-label={`${view.label}, with Anti-Fighter Barrage`}
          >
            AFB
          </Link>
        )}
        {view.units?.map((unit) => (
          <Link
            key={`unit-${unit.id}`}
            to={unitsHref(view.id, [["unit", unit.id]])}
            className={styles.chip}
            aria-label={`${view.label}, ${unit.label}`}
          >
            {unit.label}
          </Link>
        ))}
      </div>
    </article>
  );
}

function SceneCard({ scene }: { scene: SceneView }) {
  return (
    <article className={styles.card} data-show={scene.id}>
      <Link to={sceneHref(scene.id)} className={styles.head}>
        <span className={styles.label}>{scene.label}</span>
        <code className={styles.id}>show={scene.id}</code>
      </Link>
      <div className={styles.chips}>
        {scene.roll && (
          <>
            <Link
              to={sceneHref(scene.id)}
              className={styles.chip}
              aria-label={`${scene.label}, opponent roll`}
            >
              Opponent
            </Link>
            <Link
              to={sceneHref(scene.id, "own")}
              className={styles.chip}
              aria-label={`${scene.label}, own forces`}
            >
              Own forces
            </Link>
          </>
        )}
      </div>
    </article>
  );
}

export function DevIndexPage() {
  const themeClass = usePageThemeClass();
  return (
    <div className={cx(styles.root, themeClass)}>
      <header className={styles.header}>
        <h1 className={styles.title}>Dev previews</h1>
        <p className={styles.lead}>
          Every animation preview in one menu. Dev-only: the shipped build has no `/dev` routes.
        </p>
      </header>

      <main className={styles.content}>
        <section className={styles.section} aria-label="Faction animations">
          <h2 className={styles.sectionTitle}>Faction animations</h2>
          <Link to="/dev/fx" className={styles.head}>
            <span className={styles.label}>Every faction animation</span>
            <code className={styles.id}>signatures, heroes, tokens, moments, the relic</code>
          </Link>
        </section>

        <section className={styles.section} aria-label="Faction units">
          <h2 className={styles.sectionTitle}>Faction units</h2>
          <Link to="/dev/units/wall" className={styles.head}>
            <span className={styles.label}>Every unit preview on one page</span>
            <code className={styles.id}>/dev/units/wall</code>
          </Link>
          <p className={styles.note}>
            Battle, entrance, map flight and map rest for every faction unit look.
          </p>
          <div className={styles.grid}>
            {UNIT_VIEWS.map((view) => (
              <UnitCard key={view.id} view={view} />
            ))}
          </div>
        </section>

        <section className={styles.section} aria-label="Battle scenes">
          <h2 className={styles.sectionTitle}>Battle scenes</h2>
          <p className={styles.note}>
            A battle-window roll and the key-moment scenes that need a game to play in.
          </p>
          <div className={styles.grid}>
            {SCENE_VIEWS.map((scene) => (
              <SceneCard key={scene.id} scene={scene} />
            ))}
          </div>
        </section>

        <section className={styles.section} aria-label="UI">
          <h2 className={styles.sectionTitle}>UI</h2>
          <Link to="/dev/ui" className={styles.head}>
            <span className={styles.label}>Component gallery</span>
            <code className={styles.id}>windows, forms, decision frames, notices</code>
          </Link>
          <Link to="/dev/slots" className={styles.head}>
            <span className={styles.label}>Window slots board</span>
            <code className={styles.id}>every slot at once, ?banner=1, ?activity=1</code>
          </Link>
          <Link to="/dev/sounds" className={styles.head}>
            <span className={styles.label}>Sounds</span>
            <code className={styles.id}>every UI, battle, voice and music sound</code>
          </Link>
        </section>
      </main>
    </div>
  );
}

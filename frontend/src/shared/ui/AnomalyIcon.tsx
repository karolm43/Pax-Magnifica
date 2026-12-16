// Broad silhouettes for the small slice legend: fractured stone, accretion
// spiral, cloud bank, stellar ejecta and a split in space.
const marks = {
  ASTEROID_FIELD: {
    name: "Asteroid field",
    art: <g fill="#e1c4a4">
      <path d="M1 10 5 5l6 1 2 6-5 5-6-2ZM15 3l5-1 3 4-4 4-5-2ZM14 14l5-2 4 5-3 5-7-1-2-4Z" />
      <path fill="#886b59" d="m2 12 5 1 5-4 1 3-5 5-6-2Zm12 5 5 1 3-3 1 2-3 5-7-1ZM6 7l3 1-2 3-3-1Z" />
    </g>,
  },
  GRAVITY_RIFT: {
    name: "Gravity rift",
    art: <g fill="#b3dfff">
      <path d="M1 13C0 1 16-3 21 7 15 1 6 6 6 12c0 3 2 5 4 6-5 0-7-4-7-8Zm22-2c1 12-15 16-20 6 6 6 15 1 15-5 0-3-2-5-4-6 5 0 7 4 7 8Z" />
      <circle cx="12" cy="12" r="4" fill="#060813" stroke="#799def" strokeWidth="1.5" />
    </g>,
  },
  NEBULA: {
    name: "Nebula",
    art: <>
      <path fill="#d58bea" d="M2 14Q0 8 6 8C7 1 17 1 18 9 25 8 24 19 18 19L6 21Q0 20 2 14Z" />
      <path fill="#9742a7" d="M2 16q4-6 10-3t10-1q2 6-5 7L6 21Z" />
      <path fill="#fff" d="m10 6 1 4 4 1-4 1-1 4-1-4-4-1 4-1Zm7 7 1 2 2 1-2 1-1 2-1-2-2-1 2-1Z" />
    </>,
  },
  SUPERNOVA: {
    name: "Supernova",
    art: <>
      <path fill="#ff754d" d="m12 0 2 7 7-5-4 8 7 2-7 2 4 8-7-5-2 7-2-7-8 5 5-8-7-2 7-2-5-8 8 5Z" />
      <circle cx="12" cy="12" r="4.5" fill="#fff5b4" />
    </>,
  },
  ENTROPIC_SCAR: {
    name: "Entropic scar",
    art: <>
      <path fill="#ff6a92" d="M2 20 7 9l4 1 1-5L23 1l-6 8 2 4-8 2-1 5-8 3Z" />
      <path fill="#240e28" d="m1 23 8-11 4 1 1-5 9-7-7 10 1 2-8 2Z" />
    </>,
  },
};

function markFor(id: string) {
  const key = id.toUpperCase();
  return Object.hasOwn(marks, key) ? marks[key as keyof typeof marks] : null;
}

export function anomalyLabel(id: string) {
  return markFor(id)?.name;
}

export function AnomalyIcon({ id }: { id: string }) {
  const mark = markFor(id);
  if (!mark) return <span>{id.slice(0, 2)}</span>;
  return (
    <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24">
      {mark.art}
    </svg>
  );
}

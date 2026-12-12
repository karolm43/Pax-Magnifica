import { getPlanetData } from "@/entities/lookup/planets";
import { stationConvertView } from "./stationConvert";

const station = getPlanetData("loststation");
const planet = getPlanetData("jord");

const args = {
  planet: station,
  controlledBy: "sol",
  viewerFaction: "sol",
  exhausted: false,
  commodities: 3,
};

describe("Space station commodity conversion (R_space_stations notes/6)", () => {
  it("offers the item on a ready station the viewer controls", () => {
    expect(station?.planetType).toBe("SPACESTATION");
    expect(stationConvertView(args)).toEqual({
      show: true,
      disabled: false,
      reason: null,
    });
  });

  it("disables it on an exhausted station and with no commodities", () => {
    expect(stationConvertView({ ...args, exhausted: true })).toMatchObject({
      show: true,
      disabled: true,
    });
    expect(stationConvertView({ ...args, exhausted: true }).reason).toMatch(/exhausted/);
    expect(stationConvertView({ ...args, commodities: 0 })).toMatchObject({
      show: true,
      disabled: true,
    });
    expect(stationConvertView({ ...args, commodities: 0 }).reason).toMatch(/commodities/);
  });

  it("never shows it for another player's station or a normal planet", () => {
    expect(stationConvertView({ ...args, viewerFaction: "hacan" }).show).toBe(false);
    expect(stationConvertView({ ...args, controlledBy: null }).show).toBe(false);
    expect(stationConvertView({ ...args, planet }).show).toBe(false);
  });
});

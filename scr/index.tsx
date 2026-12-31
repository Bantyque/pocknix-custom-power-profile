import { callable, definePlugin } from "@decky/api";
import { ButtonItem, PanelSection, PanelSectionRow, Router, SliderField, ToggleField, staticClasses } from "@decky/ui";
import { useEffect, useState } from "react";

type Policy = "policy0" | "policy4" | "policy7";
type Values = Record<Policy | "gpu_min" | "gpu_max", number>;
type State = {
  freqs: Record<Policy | "gpu", number[]>;
  values: Values;
  profile: string;
  per_game: boolean;
  has_section: boolean;
  now: Record<Policy | "gpu", number>;
  temps: { cpu: number; gpu: number };
  error: string;
};
type Result = { ok: boolean; detail: string };

const getState = callable<[], State>("get_state");
const setGame = callable<[appid: number | null], void>("set_game");
const save = callable<[values: Values], void>("save");
const setPerGame = callable<[enabled: boolean], void>("set_per_game");
const restore = callable<[], Result>("restore_profile");
const activate = callable<[], Result>("activate");

const app = () => (Router as any).MainRunningApp;
const appId = (): number | null => (app() ? Number(app().appid) : null);
const atMost = (list: number[], v: number) => list.filter((f) => f <= v).pop() ?? list[0];
const cpuMhz = (khz: number) => Math.round(khz / 1000);
const gpuMhz = (hz: number) => Math.round(hz / 1e6);

function Freq(props: { label: string; list: number[]; value: number; onPick: (v: number) => void }) {
  return (
    <PanelSectionRow>
      <SliderField
        label={props.label}
        min={0}
        max={props.list.length - 1}
        step={1}
        value={Math.max(0, props.list.indexOf(props.value))}
        showValue={false}
        onChange={(i: number) => props.onPick(props.list[i])}
      />
    </PanelSectionRow>
  );
}

function Panel() {
  const [s, setS] = useState<State | null>(null);
  const [advanced, setAdvanced] = useState(false);
  const [message, setMessage] = useState("");

  const refresh = async () => {
    await setGame(appId());
    setS(await getState());
  };
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 2000);
    return () => clearInterval(t);
  }, []);

  if (!s) return <PanelSection>Reading frequencies…</PanelSection>;
  const v = s.values;
  const f = s.freqs;
  const change = async (patch: Partial<Values>) => {
    const next = { ...v, ...patch };
    setS({ ...s, values: next });
    await save(next);
  };
  // one CPU slider drives the big cores; little cores keep their own value
  const pickCpu = (big: number) =>
    change({ policy7: big, policy4: atMost(f.policy4, (Math.max(...f.policy4) * big) / Math.max(...f.policy7)) });
  const press = async (action: () => Promise<Result>) => {
    setMessage("Working…");
    setMessage((await action()).detail);
    refresh();
  };

  return (
    <>
      <PanelSection title={app() ? String(app().display_name) : "All games"}>
        {s.profile !== "Custom" && (
          <>
            <PanelSectionRow>
              Active profile is {s.profile || "unknown"}. Sliders apply only in Custom.
            </PanelSectionRow>
            {s.has_section && (
              <PanelSectionRow>
                <ButtonItem layout="below" onClick={() => press(activate)}>Switch to Custom</ButtonItem>
              </PanelSectionRow>
            )}
          </>
        )}
        {app() && (
          <PanelSectionRow>
            <ToggleField
              label="Own settings for this game"
              checked={s.per_game}
              onChange={async (on: boolean) => {
                await setPerGame(on);
                refresh();
              }}
            />
          </PanelSectionRow>
        )}
        {!advanced && (
          <Freq label={`Max CPU ${cpuMhz(v.policy7)} MHz`} list={f.policy7} value={v.policy7} onPick={pickCpu} />
        )}
        {advanced &&
          (["policy7", "policy4", "policy0"] as Policy[]).map((p) => (
            <Freq
              key={p}
              label={`${{ policy7: "Prime", policy4: "Big", policy0: "Little" }[p]} cores ${cpuMhz(v[p])} MHz`}
              list={f[p]}
              value={v[p]}
              onPick={(x) => change({ [p]: x })}
            />
          ))}
        <Freq
          label={`Max GPU ${gpuMhz(v.gpu_max)} MHz`}
          list={f.gpu}
          value={v.gpu_max}
          onPick={(x) => change({ gpu_max: x, gpu_min: Math.min(v.gpu_min, x) })}
        />
        <Freq
          label={`Min GPU ${gpuMhz(v.gpu_min)} MHz`}
          list={f.gpu}
          value={v.gpu_min}
          onPick={(x) => change({ gpu_min: x, gpu_max: Math.max(v.gpu_max, x) })}
        />
        <PanelSectionRow>
          <ToggleField label="Separate CPU sliders" checked={advanced} onChange={setAdvanced} />
        </PanelSectionRow>
      </PanelSection>
      <PanelSection title="Now">
        <PanelSectionRow>
          CPU {cpuMhz(s.now.policy0)} / {cpuMhz(s.now.policy4)} / {cpuMhz(s.now.policy7)} MHz, {s.temps.cpu}°C
          <br />
          GPU {gpuMhz(s.now.gpu)} MHz, {s.temps.gpu}°C
        </PanelSectionRow>
        {s.error && <PanelSectionRow>Could not apply: {s.error}</PanelSectionRow>}
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => press(restore)}>Restore Custom profile</ButtonItem>
        </PanelSectionRow>
        {message && <PanelSectionRow>{message}</PanelSectionRow>}
      </PanelSection>
    </>
  );
}

export default definePlugin(() => {
  // keeps per-game settings following the running game while the menu is closed
  const timer = setInterval(() => setGame(appId()), 3000);
  return {
    name: "RP5 Custom Power",
    titleView: <div className={staticClasses.Title}>RP5 Custom Power</div>,
    content: <Panel />,
    icon: <span>⚡</span>,
    onDismount: () => clearInterval(timer),
  };
});

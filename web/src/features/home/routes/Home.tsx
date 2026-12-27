import { useLayoutEffect, useReducer, useRef, useState } from "react";

import { readStoredLang, setLang } from "@/shared/i18n";

import { adDemoReducer, demoOf, stepReached, type ExampleKey } from "../adDemo";
import { Assurance } from "../components/Assurance";
import { Closing, SiteFooter } from "../components/Closing";
import { Examples } from "../components/Examples";
import { FeatureCards } from "../components/FeatureCards";
import { Hero } from "../components/Hero";
import page from "../components/page.module.css";
import { Questions } from "../components/Questions";
import { SiteHeader } from "../components/SiteHeader";
import { Workflow } from "../components/Workflow";
import { prefersLessMotion, scrollTo } from "../motion";

/** How long "Generate Ad" seems to work, so the change is noticed. */
const GENERATE_MS = 600;

/** The home page at /next/: what AdBanao does, a sample ad to try in the browser, examples and questions. */
export function Home() {
  const [demo, dispatch] = useReducer(adDemoReducer, "fashion", demoOf);
  const [touring, setTouring] = useState(false);
  const stage = useRef<HTMLDivElement>(null);
  const workflow = useRef<HTMLElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  // The old pages keep the language to themselves and only store it, so it is read again when the page opens.
  useLayoutEffect(() => {
    setLang(readStoredLang());
    return () => {
      clearTimeout(timer.current);
    };
  }, []);

  const generate = () => {
    clearTimeout(timer.current);
    dispatch({ type: "generate" });
    timer.current = setTimeout(
      () => {
        dispatch({ type: "generated" });
      },
      prefersLessMotion() ? 0 : GENERATE_MS,
    );
  };
  const tryExample = (key: ExampleKey) => {
    dispatch({ type: "example", key });
    generate();
    scrollTo(stage.current);
  };
  const showStep = (step: number) => {
    scrollTo(stage.current);
    // Approving happens in the app, so the last step has nothing of its own in the sample.
    const target = stage.current?.querySelector<HTMLElement>(`[data-step="${String(Math.min(step, 3))}"]`);
    target?.focus({ preventScroll: true });
  };

  return (
    <div className={page.page}>
      <SiteHeader />
      <main>
        <Hero
          demo={demo}
          dispatch={dispatch}
          onGenerate={generate}
          stage={stage}
          onTour={() => {
            scrollTo(workflow.current, "center");
            setTouring(true);
          }}
        />
        <FeatureCards />
        <Workflow
          ref={workflow}
          reached={stepReached(demo)}
          touring={touring}
          onTourEnd={() => {
            setTouring(false);
          }}
          onPick={showStep}
        />
        <Examples onTry={tryExample} />
        <Assurance />
        <Questions />
        <Closing />
      </main>
      <SiteFooter />
    </div>
  );
}

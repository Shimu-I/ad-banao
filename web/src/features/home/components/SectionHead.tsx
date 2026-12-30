import type { ReactNode } from "react";

import styles from "./page.module.css";

/** Props of {@link SectionHead}. */
export interface SectionHeadProps {
  /** The id of the title, for the `aria-labelledby` of the section. */
  id: string;
  /** The small line above the title. */
  eyebrow: ReactNode;
  title: ReactNode;
  children?: ReactNode;
}

/** The centred heading of a section; what stands under the title goes inside. */
export function SectionHead({ id, eyebrow, title, children }: SectionHeadProps) {
  return (
    <div className={styles.sectionHead}>
      <p className={styles.eyebrow}>{eyebrow}</p>
      <h2 id={id} className={styles.sectionTitle}>
        {title}
      </h2>
      {children}
    </div>
  );
}

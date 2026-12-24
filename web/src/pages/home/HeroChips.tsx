import adReady from "../hero-new/assets/ad-ready.webp";
import chart from "../hero-new/assets/chart.webp";
import detailsChecked from "../hero-new/assets/details-checked.webp";
import image from "../hero-new/assets/image.webp";
import megaphone from "../hero-new/assets/megaphone.webp";

/** Glass chips that float in the air around the hero card (CSS in hero-polish.css). They never take clicks. */
export function HeroChips() {
  return (
    <div className="hh-chips" aria-hidden="true">
      <img className="hh-chip hh-details" src={detailsChecked} alt="" />
      <img className="hh-chip hh-ready" src={adReady} alt="" />
      <img className="hh-chip hh-mega" src={megaphone} alt="" />
      <img className="hh-chip hh-image" src={image} alt="" />
      <img className="hh-chip hh-chart" src={chart} alt="" />
    </div>
  );
}

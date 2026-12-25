import React from "react";
type IconName = "library" | "overview" | "interview" | "examinations" | "investigations" | "reasoning" | "progress" | "data-sources" | "developer" | "pin";
const paths: Record<IconName, React.ReactNode> = {
  library: <><rect x="3" y="5" width="7" height="15" rx="1"/><rect x="14" y="5" width="7" height="15" rx="1"/><path d="M6 9h1m10 0h1M6 13h1m10 0h1"/></>,
  overview: <><rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M8 10h8m-8 4h8m-8 4h5"/></>,
  interview: <><path d="M20 11a7 7 0 0 1-7 7H8l-5 3v-6a7 7 0 0 1-1-4 9 9 0 0 1 18 0Z"/><path d="M7 11h.01m5 0h.01m5 0h.01" strokeWidth="3"/></>,
  examinations: <><path d="M5 3v5a4 4 0 0 0 8 0V3M3 3h4m4 0h4m-6 9v4a5 5 0 0 0 10 0v-2"/><circle cx="19" cy="12" r="2"/></>,
  investigations: <><path d="M9 3h6m-5 0v7l-6 9a1 1 0 0 0 1 2h14a1 1 0 0 0 1-2l-6-9V3M7 15h10"/><path d="M11 18h.01m3-2h.01" strokeWidth="3"/></>,
  reasoning: <><path d="M6 4h12v17H6zM9 8h6m-6 4h6m-6 4h3"/><path d="m15 17 2 2 4-5"/></>,
  progress: <><path d="M3 20h18M5 17v-5m5 5V8m5 9V5m5 12V3"/><path d="m3 8 5-4 4 1 6-4"/></>,
  "data-sources": <><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 4 16 4 16 0V5M4 12v7c0 4 16 4 16 0v-7"/></>,
  pin: <><path d="m8 3 8 0-1 6 3 3v2H6v-2l3-3-1-6m4 11v7"/></>,
  developer: <><rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 9 3 3-3 3m6 0h4"/></>,
};
export function GameIcon({name}: {name:IconName}) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{paths[name]}</svg>;
}
// Decorative original art, identical regardless of case truth. No patient likeness or signal.
export function RoomArtwork({variant="room"}:{variant?:"room"|"library"|"lab"|"desk"}) {
  const id=React.useId().replace(/:/g,"");
  const [unavailable,setUnavailable]=React.useState(false);
  if(!unavailable) return <img className={'work-room-art work-room-art-'+variant}
    src={variant==="lab"?new URL("./artwork/ward-lab.webp",import.meta.url).href:
      variant==="desk"?new URL("./artwork/ward-desk.webp",import.meta.url).href:
      new URL("./artwork/ward-room.webp",import.meta.url).href}
    width={1200} height={720} alt="" aria-hidden="true" onError={()=>setUnavailable(true)}/>;
  if(variant==="lab"||variant==="desk")return <svg viewBox="0 0 120 72" aria-hidden="true" focusable="false" className={'work-room-art work-room-art-'+variant}>
    <rect width="120" height="72" fill="#204b5a"/>
    <svg x="42" y="18" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#bce5de" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">{paths[variant==="lab"?"investigations":"reasoning"]}</svg>
  </svg>;
  return <svg viewBox="0 0 500 260" aria-hidden="true" focusable="false" className={'work-room-art work-room-art-'+variant}>
    <defs>
      <linearGradient id={id+"wall"} x1="0" x2="1" y1="0" y2="1"><stop stopColor="#2b5967"/><stop offset="1" stopColor="#102d43"/></linearGradient>
      <linearGradient id={id+"floor"} x1="0" x2="0" y1="0" y2="1"><stop stopColor="#275460"/><stop offset="1" stopColor="#132e40"/></linearGradient>
      <linearGradient id={id+"glass"} x1="0" x2="1" y1="0" y2="1"><stop stopColor="#b9e3de"/><stop offset="1" stopColor="#5d9fae"/></linearGradient>
      <linearGradient id={id+"mattress"} x1="0" x2="0" y1="0" y2="1"><stop stopColor="#dfefec"/><stop offset="1" stopColor="#a1c8cc"/></linearGradient>
      <radialGradient id={id+"glow"}><stop stopColor="#86e4c9" stopOpacity=".22"/><stop offset="1" stopColor="#86e4c9" stopOpacity="0"/></radialGradient>
    </defs>
    <path d="M0 0H500V190H0Z" fill={'url(#'+id+'wall)'}/>
    <path d="M0 183 500 164V260H0Z" fill={'url(#'+id+'floor)'}/>
    <ellipse cx="297" cy="111" rx="180" ry="160" fill={'url(#'+id+'glow)'}/>
    <g fill="none" stroke="#90b4b8" strokeOpacity=".22"><path d="M0 183 500 164M0 211 500 189M0 242 500 218M60 260 238 174M270 260 333 170M458 260 431 166"/><path d="M48 0v178M470 0v166"/></g>
    <g transform="translate(282 20)">
      <rect x="0" y="0" width="150" height="104" rx="5" fill="#153846" stroke="#548292" strokeWidth="3"/>
      <rect x="8" y="8" width="134" height="88" rx="2" fill={'url(#'+id+'glass)'}/>
      <path d="M9 69 44 42 73 60 105 27 142 47V96H8Z" fill="#497e8f" opacity=".8"/>
      <path d="M9 80 46 62 70 72 109 52 142 65V96H8Z" fill="#315e72"/>
      <circle cx="108" cy="30" r="12" fill="#f1d8a4" opacity=".85"/>
      <path d="M75 5v94M5 52h140" stroke="#204a5b" strokeWidth="5"/>
      <path d="M13 14h53m16 0h44" stroke="#effaf3" strokeOpacity=".55" strokeWidth="2"/>
    </g>
    <g transform="translate(32 16)">
      <rect x="0" y="0" width="100" height="122" rx="4" fill="#9fb4bc" stroke="#5b8291" strokeWidth="3"/>
      <path d="M50 4v114M4 30h92M4 84h92" stroke="#466879" strokeWidth="2"/>
      <rect x="10" y="7" width="32" height="15" rx="3" fill="#d7e9e9"/><rect x="57" y="7" width="32" height="15" rx="3" fill="#d7e9e9"/>
      <path d="M42 53v12m16-12v12m-16 29v15m16-15v15" stroke="#244d5c" strokeWidth="3" strokeLinecap="round"/>
    </g>
    <g transform="translate(156 34)">
      <rect x="0" y="0" width="80" height="53" rx="5" fill="#0b2533" stroke="#7ea7aa" strokeWidth="2"/>
      <rect x="7" y="7" width="66" height="32" rx="2" fill="#214854"/>
      <path d="M33 16v14m-7-7h14" stroke="#9fe2cb" strokeWidth="3" strokeLinecap="round"/>
      <path d="M25 47h30M40 53v10m-21 0h42" stroke="#89a8ad" strokeWidth="3"/>
      <rect x="1" y="65" width="79" height="7" rx="3" fill="#789da4"/>
      <path d="M13 72v60m55-60v60" stroke="#8ba9ad" strokeWidth="5"/>
      <circle cx="13" cy="135" r="4" fill="#0e2838"/><circle cx="68" cy="135" r="4" fill="#0e2838"/>
    </g>
    <ellipse cx="298" cy="224" rx="147" ry="22" fill="#08202c" opacity=".55"/>
    <g transform="translate(150 112)">
      <path d="M0 12 77-15 272-3 200 27Z" fill="#e1eeec" stroke="#93b9bd" strokeWidth="2"/>
      <path d="M0 12v22l200 20 72-31V-3l-72 30Z" fill={'url(#'+id+'mattress)'}/>
      <path d="M200 27v27" stroke="#6b969d" strokeWidth="2"/>
      <path d="M12 38v40m185-26v38m64-71v40" stroke="#acc2c5" strokeWidth="6" strokeLinecap="round"/>
      <g fill="#183c4d" stroke="#7b9da7" strokeWidth="2"><circle cx="12" cy="80" r="7"/><circle cx="197" cy="92" r="7"/><circle cx="261" cy="61" r="6"/></g>
      <path d="M7 9 40-3 97 0 63 14Z" fill="#f2f3e7" stroke="#c2d5d3"/>
      <path d="M95 0 136-14 260-5 194 24 83 13Z" fill="#76b4b4"/>
      <path d="m83 13 111 11 66-29v18l-66 29-111-10Z" fill="#4a8f99"/>
      <path d="m113 7 109 7m-97-15 111 7" stroke="#bce3d8" strokeWidth="2" opacity=".8"/>
      <path d="M4 4V-17l41-15v20M200 13V-2l72-30v29" fill="none" stroke="#b4d2d7" strokeWidth="5" strokeLinejoin="round"/>
    </g>
    <g transform="translate(63 165)">
      <ellipse cx="30" cy="68" rx="36" ry="8" fill="#0a2637" opacity=".6"/>
      <path d="M29 4v58m-20 1h40" stroke="#9ebdc1" strokeWidth="4" strokeLinecap="round"/>
      <ellipse cx="29" cy="4" rx="26" ry="8" fill="#cba680"/>
      <path d="M17 2h25l-4-17H21Z" fill="#d7e3df"/><path d="M42-12h5v9h-5" fill="none" stroke="#d7e3df" strokeWidth="2"/>
    </g>
    <g transform="translate(445 146)"><path d="M10 62h-11l-5-26h21Z" fill="#caab8d"/><path d="M5 37V7M5 24-6 10M5 27 17 13" fill="none" stroke="#a3c6a9" strokeWidth="3" strokeLinecap="round"/><ellipse cx="-5" cy="10" rx="5" ry="11" fill="#73a88c" transform="rotate(-35 -5 10)"/><ellipse cx="17" cy="12" rx="5" ry="11" fill="#98baa0" transform="rotate(42 17 12)"/><ellipse cx="5" cy="4" rx="4" ry="9" fill="#88bca3"/></g>
    {variant==="library"&&<g transform="translate(218 68) rotate(-8)"><rect width="66" height="90" rx="6" fill="#f2e7ce" stroke="#b7c8be" strokeWidth="2"/><rect x="18" y="-4" width="30" height="12" rx="4" fill="#aec6c3"/><path d="M12 26h42M12 39h35M12 52h42M12 65h27" stroke="#6b9396" strokeWidth="3" strokeLinecap="round"/><path d="M45 73l5 5 9-12" fill="none" stroke="#377c76" strokeWidth="3" strokeLinecap="round"/></g>}
  </svg>;
}
export function PracticeHero({recommendedLabel,onStart,enabled=false}:{recommendedLabel?:string;onStart?:()=>void;enabled?:boolean}) {
  return <section className="work-game-hero" aria-label="Diagnostic practice introduction">
    <div className="work-hero-copy"><span className="work-hero-kicker">Clinical simulation / Training ward</span>
      <h2>Every patient has a story.</h2><p>Build a differential from the history, examine the patient, order investigations and defend your conclusion.</p>
      {recommendedLabel&&onStart&&<div className="work-hero-launch">
        <button type="button" className="work-hero-start" disabled={!enabled} onClick={onStart}><GameIcon name="library"/>Start recommended practice</button>
        <span className="work-hero-mode">Mode: {recommendedLabel.replace(/^Start /,"")}</span>
      </div>}
      <div className="work-hero-tags"><span>Fictional patients</span><span>Evidence-led reasoning</span><span>Simulated time</span></div>
      <a className="work-hero-browse" href="#library-search">Browse or filter case formats</a>
    </div><RoomArtwork variant="library"/>
  </section>;
}

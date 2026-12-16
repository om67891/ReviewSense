import React from "react";

export function HeroProductShowcase({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 460 280"
      fill="none"
      aria-hidden="true"
      className={`w-full max-w-[440px] h-auto select-none ${className}`}
    >
      <defs>
        <linearGradient id="mintBlob" x1="120" y1="20" x2="430" y2="250" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#CBE5DA" stopOpacity="0.85" />
          <stop offset="100%" stopColor="#E6F2EC" stopOpacity="0.65" />
        </linearGradient>
        <linearGradient id="laptopScreen" x1="215" y1="82" x2="365" y2="215" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#0F332A" />
          <stop offset="55%" stopColor="#1B5E4D" />
          <stop offset="100%" stopColor="#65A38D" />
        </linearGradient>
        <linearGradient id="phoneBack" x1="150" y1="45" x2="230" y2="230" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#B8CAC3" />
          <stop offset="100%" stopColor="#8CA49B" />
        </linearGradient>
      </defs>

      {/* Soft mint organic backdrop */}
      <path
        d="M170 65C220 20 355 15 405 72C455 129 448 212 390 232C332 252 145 256 125 198C105 140 120 110 170 65Z"
        fill="url(#mintBlob)"
      />

      {/* Forest accent sparkles */}
      <path d="M300 22L305 6M314 31L328 19M321 43L337 40" stroke="#145343" strokeWidth="3" strokeLinecap="round" />

      {/* Ground shadows */}
      <ellipse cx="220" cy="242" rx="165" ry="11" fill="#152D28" fillOpacity="0.09" />

      {/* Sleek Ultrabook */}
      <rect x="210" y="76" width="160" height="114" rx="10" fill="#1E293B" />
      <rect x="216" y="82" width="148" height="101" rx="5" fill="url(#laptopScreen)" />
      <path d="M216 146C258 118 308 172 364 128V183H216V146Z" fill="#0B251E" fillOpacity="0.45" />
      <path d="M185 190H392L382 222C380 227 375 230 370 230H202C196 230 191 226 189 220L185 190Z" fill="#DCE5E1" />
      <rect x="255" y="196" width="66" height="18" rx="3" fill="#B8C7C1" />

      {/* Modern Flagship Smartphone */}
      <rect x="148" y="42" width="90" height="182" rx="18" fill="url(#phoneBack)" stroke="#708B81" strokeWidth="1.5" />
      <rect x="157" y="51" width="38" height="44" rx="10" fill="#9BB2A9" stroke="#6E877D" strokeWidth="1.2" />
      <circle cx="169" cy="64" r="7" fill="#1F2937" />
      <circle cx="169" cy="64" r="3" fill="#475569" />
      <circle cx="185" cy="74" r="7" fill="#1F2937" />
      <circle cx="185" cy="74" r="3" fill="#475569" />
      <circle cx="169" cy="84" r="6.5" fill="#1F2937" />
      <circle cx="184" cy="59" r="3" fill="#FEF3C7" />

      {/* White Wireless Over-Ear Headphones */}
      <path
        d="M58 172V132C58 88 94 56 132 56C170 56 196 90 196 132V168"
        stroke="#E8ECEA"
        strokeWidth="16"
        strokeLinecap="round"
      />
      <path
        d="M60 128C60 88 94 58 132 58C168 58 194 88 194 128"
        stroke="#F7F9F8"
        strokeWidth="9"
        strokeLinecap="round"
      />
      {/* Left Earcup */}
      <ellipse cx="64" cy="184" rx="28" ry="38" fill="#E6EAE8" stroke="#D1D9D6" strokeWidth="2" />
      <ellipse cx="70" cy="184" rx="18" ry="27" fill="#CFD7D3" />
      {/* Right Earcup */}
      <ellipse cx="168" cy="186" rx="28" ry="38" fill="#F1F4F2" stroke="#D1D9D6" strokeWidth="2" />
      <ellipse cx="161" cy="186" rx="17" ry="27" fill="#DCE3DF" />

      {/* Minimal White Ceramic Pot + Succulent */}
      <path d="M366 178H418L411 226C410 230 406 233 402 233H382C378 233 374 230 373 226L366 178Z" fill="#F3F6F4" stroke="#D4DFDA" strokeWidth="1.5" />
      <path d="M392 178C384 166 372 162 365 166C372 175 381 178 392 178Z" fill="#4D7C6B" />
      <path d="M392 178C400 166 412 162 419 166C412 175 403 178 392 178Z" fill="#3D6B5B" />
      <path d="M392 178C386 160 388 148 392 142C396 148 398 160 392 178Z" fill="#5D927E" />
      <path d="M385 176C374 158 375 147 380 144C386 150 388 164 385 176Z" fill="#6AA18D" />
      <path d="M399 176C410 158 409 147 404 144C398 150 396 164 399 176Z" fill="#4A7A69" />
    </svg>
  );
}

import { useId } from 'react'

export function Sky() {
  return (
    <svg className="sky" viewBox="0 0 640 225" fill="none" aria-hidden>
      <defs>
        <linearGradient id="fade">
          <stop stopColor="white" stopOpacity="0" />
          <stop offset=".35" stopColor="white" />
        </linearGradient>
        <mask id="mist">
          <rect width="640" height="225" fill="url(#fade)" />
        </mask>
        <linearGradient id="hill" x1="0" x2=".4" y1="0" y2="1">
          <stop stopColor="#b7b2ed" />
          <stop offset="1" stopColor="#d4d1fa" />
        </linearGradient>
        <linearGradient id="wing" x1="0" y1="0" x2=".85" y2=".75">
          <stop stopColor="#b0a4f9" />
          <stop offset="1" stopColor="#7964da" />
        </linearGradient>
      </defs>
      <g mask="url(#mist)">
        <circle cx="433" cy="115" r="82" fill="#f6f3ff" />
        <circle cx="433" cy="115" r="93" stroke="#fff" strokeOpacity=".65" />
        <path
          fill="#fff"
          opacity=".82"
          d="M112 97q8-15 26-12 15-32 53-15 12 4 17 14 25-1 30 13zm363-18q15-18 33-12 26-41 58-4 31-4 41 16zM250 133q14-17 26-12 19-26 42 0 24-2 30 12z"
        />
        <path
          fill="#d5d1fa"
          d="M0 216 91 156l29 9 61-33 29 11 12-6 43 35 41-14 41 8 84-41 26 6 71-29 58 27 54-22v120H0Z"
        />
        <path
          fill="url(#hill)"
          d="M0 226l124-15 88-41 34 4 36-9 30 9 52-13 43 4 64-24 42-4 71-33 56-12v137z"
        />
        <path fill="#a9a4e5" opacity=".72" d="M244 226q49-36 114-35 73 2 128-20 105-44 154-37v93" />
        <path fill="#928bd9" opacity=".62" d="M410 227q48-38 101-39 74-6 129-45v87" />
        {Array.from({ length: 13 }, (_, i) => (
          <path
            key={i}
            d={
              'M' +
              (500 + i * 12) +
              ' ' +
              (206 - 0.3 * i * i - 8 * Math.cos(i * 3.8)) +
              'l-5 10h3l-6 9h4l-7 22h22l-7-22h4l-6-9h3z'
            }
            fill="#827bc7"
            opacity=".62"
          />
        ))}
        <path
          d="M22 218C144 183 123 107 222 97c100-11 105 79 44 67-53-12-19-102 103-72"
          stroke="#8571d8"
          strokeDasharray="6 7"
          strokeWidth="2"
          strokeLinecap="round"
        />
      </g>
      <g transform="translate(349 19) rotate(-4 90 61)">
        <path fill="#9a88ed" d="M0 51 182 8 53 80Z" />
        <path fill="#5342af" d="M53 80 182 8 76 91l-24 26Z" />
        <path fill="#ae9cf9" d="m52 117 18-37L182 8Z" />
        <path fill="url(#wing)" d="M70 80 182 8l-57 118Z" />
        <path d="M0 51 182 8 70 80" stroke="#fff" strokeWidth="1.3" opacity=".8" />
      </g>
      {[
        [309, 49, 6],
        [547, 103, 8],
        [583, 30, 5],
        [223, 59, 5],
        [325, 127, 4],
      ].map(([x, y, s]) => (
        <path
          key={x}
          d={
            'M' +
            x +
            ' ' +
            (y - s) +
            'q1 ' +
            s +
            ' ' +
            s +
            ' ' +
            s +
            'q-' +
            s +
            ' 1 -' +
            s +
            ' ' +
            s +
            'q-1 -' +
            s +
            ' -' +
            s +
            ' -' +
            s +
            'q' +
            s +
            ' -1 ' +
            s +
            ' -' +
            s
          }
          fill="#9283e3"
        />
      ))}
    </svg>
  )
}

export function Cover({ color }: { color: string }) {
  const id = useId()
  const type = color === '#318d82' ? 1 : color === '#d99145' ? 2 : 0
  const pts = Array.from({ length: 4 }, (_, i) =>
    Array.from({ length: [3, 5, 5, 3][i] }, (_, j) => [
      100 + i * 52,
      60 + (j - (i === 0 || i === 3 ? 1 : 2)) * 21,
    ]),
  )
  const line = (n: number, swap: boolean) =>
    Array.from({ length: 51 }, (_, i) => {
      const u = swap ? n : i / 25 - 1,
        v = swap ? i / 25 - 1 : n
      return (
        (i ? 'L' : 'M') +
        (180 + (u - v) * 79) +
        ' ' +
        (84 + (u + v) * 17 - 43 * (u * u + v * v) + 15 * Math.sin(u * 3 + 1) * Math.cos(v * 3))
      )
    }).join(' ')
  return (
    <svg className="cover" viewBox="0 0 360 120" preserveAspectRatio="xMidYMid slice" style={{ color }}>
      <defs>
        <pattern width="13" height="13" patternUnits="userSpaceOnUse" id={id}>
          <circle cx="4" cy="4" r=".96" fill="currentColor" opacity=".25" />
        </pattern>
      </defs>
      <rect width="360" height="120" fill="currentColor" opacity=".17" />
      <rect width="360" height="120" fill={'url(#' + id + ')'} />
      {type === 0 ? (
        <g>
          <circle
            cx="180"
            cy="60"
            r="99"
            stroke="currentColor"
            fill="white"
            fillOpacity=".25"
            strokeOpacity=".15"
          />
          {pts
            .slice(0, -1)
            .map((col, i) =>
              col.map(([x, y]) =>
                pts[i + 1].map(([a, b]) => (
                  <path
                    key={[x, y, a, b].join()}
                    d={'M' + x + ' ' + y + 'L' + a + ' ' + b}
                    stroke="currentColor"
                    opacity=".55"
                    strokeWidth=".85"
                  />
                )),
              ),
            )}
          {pts.flat().map(([x, y], i) => (
            <circle
              key={i}
              cx={x}
              cy={y}
              r="4.7"
              stroke="currentColor"
              strokeWidth="1.6"
              fill={i % 3 ? 'white' : 'currentColor'}
            />
          ))}
        </g>
      ) : type === 1 ? (
        <g>
          {Array.from({ length: 27 }, (_, i) => (
            <path
              key={i}
              stroke="currentColor"
              strokeWidth=".9"
              opacity=".65"
              fill="none"
              d={line(i / 13 - 1, false) + line(i / 13 - 1, true)}
            />
          ))}
          <path
            d="M115 49 Q158 39 161 74 T208 94"
            stroke="#224f5a"
            strokeDasharray="4 3"
            strokeWidth="1.9"
            fill="none"
          />
          <circle cx="208" cy="94" r="4.5" fill="#255360" stroke="white" />
        </g>
      ) : (
        <g
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinejoin="round"
          transform="translate(175 60) rotate(-8)"
        >
          <rect x="-49" y="-32" width="97" height="68" rx="6" fill="#ffe0bc" />
          <rect x="-40" y="-39" width="97" height="68" rx="6" fill="#fffaf5" />
          <path d="M-25-6h40M-25 4h60M-25 14h30" strokeWidth="3" opacity=".65" />
          <text x="-25" y="-15" fontFamily="Georgia" fontSize="21" fill="currentColor" stroke="none">
            Aa
          </text>
          <circle cx="43" cy="6" r="22" fill="white" fillOpacity=".75" strokeWidth="5" />
          <path d="M58 22l18 18" strokeWidth="9" strokeLinecap="round" />
          <path d="M-81-16h22M-86-7h17M-70 12h13M63-29l10-7M68-20h15" />
        </g>
      )}
    </svg>
  )
}

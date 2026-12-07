// The privacy notice, one source for the Privacy screen and docs/privacy.md (a test keeps them equal).
// DRAFT: Cristea approves the text before merge (week_5_prompt.md, W5-8). Retention: plan section 8
// and Ionut's server retention job (segments 12 months, game events season end + 30 days).
export const PRIVACY_TITLE = 'Privacy notice';

export const PRIVACY_NOTICE: { heading: string; body: string }[] = [
  {
    heading: 'Why we use your data',
    body: 'FloorWars is a stair-climbing game between faculties. We use your data to count your climbs, score your team and show the standings. Activity data is personal data under GDPR, and we treat it that way.',
  },
  {
    heading: 'What we upload',
    body: 'Your university e-mail address and your team. For each climb: when it happened, the building, the steps, the height gained, how long it took and a score for how much it looked like stairs. If you answer "Was this a stair climb?" on History, we store your answer until you delete your account. Raw sensor readings never leave your phone.',
  },
  {
    heading: 'What stays on your phone',
    body: 'The raw sensor readings, your sign-in on the Android Keystore, and climbs that are waiting to upload. FloorWars does not use your location.',
  },
  {
    heading: 'How long we keep it',
    body: 'Climbs are kept for 12 months. Climbs that did not count and anti-cheat flags that are resolved are kept for 30 days. Unresolved flags are kept for 365 days. Game events are kept until the season ends, plus 30 days.',
  },
  {
    heading: 'Your rights',
    body: 'Export my data on the You tab saves everything we hold about you as a file. Delete my account removes your climbs, points and team membership for good.',
  },
  {
    heading: 'Age',
    body: 'FloorWars is for people aged 18 or older. We do not accept younger users.',
  },
  {
    heading: 'Contact',
    body: 'Questions about your data: open an issue at https://github.com/AlexandruCL/FloorWars/issues.',
  },
];

import { ISSUES } from '../config.ts';
import { Columns, Title } from '../parts/bits.tsx';

export const Providers = () => (
  <>
    <Title about="An email says what will stop. A migration kit finds your customers’ old calls and changes them, so they move before the date.">Retiring an API? Ship the fix with the notice</Title>
    <section className="band"><div className="wide pair">
      <div>
        <h2>Migration kit</h2>
        <p className="lead">One file with your deprecations and renames. Your customers run it and get a change to review, checked by their own tests.</p>
        <pre tabIndex={0}>{`$ deprecify kit init old.json new.json -o kit.toml
$ deprecify kit check kit.toml

# your customers
$ deprecify check . --kit kit.toml
$ deprecify migrate . --kit kit.toml --verify`}</pre>
      </div>
      <div>
        <h2>Agent check</h2>
        <p className="lead">See whether AI agents can still use your API correctly, from your docs alone.</p>
        <pre tabIndex={0}>{`$ deprecify agent-check openapi.json
1 of 3 attempts worked (33%)

✔ attempt 1
✖ attempt 2: never called POST /chat/completions
✖ attempt 3: left out the body field ‘messages’`}</pre>
      </div>
    </div></section>
    <section className="band night"><div className="wide">
      <h2>How a kit reaches your customers</h2>
      <Columns count={4} items={[
        ['You compare', 'Deprecify reads your old and new API description, and drafts the kit.'],
        ['You complete it', 'Add what a description can’t say, such as what replaces a removed call.'],
        ['You publish it', 'Put the file on your own site, next to the notice.'],
        ['They get a pull request', 'From a workflow you give them. Their tests check it, and they decide when to merge.'],
      ]} />
    </div></section>
    <section className="band"><div className="wide">
      <h2>Have a shutdown coming up?</h2>
      <p className="lead">Kits are a prototype: they fix renames only. We’re looking for API companies to try them with.</p>
      <p><a className="button" href={ISSUES}>Tell us about it on GitHub</a></p>
    </div></section>
  </>
);

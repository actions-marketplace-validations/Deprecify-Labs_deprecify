import { REPO, REPORT_WEAKNESS } from '../config.ts';
import { Columns, Table, Title } from '../parts/bits.tsx';

export const Security = () => (
  <>
    <Title about="Deprecify reads your code and never runs it, except your own tests, in a container, when you ask for a fix. There is no account, no tracking and no server of ours in between.">What runs where, and what leaves your computer</Title>
    <section className="band"><div className="wide">
      <h2>Everything that uses the internet</h2>
      <Table head={['What you do', 'What it uses the internet for', 'What leaves your computer']} rows={[
        ['Scan and check', 'Nothing', 'Nothing'],
        ['Audit, and open the dashboard', 'The next two rows, and Settings turns off each', 'The page itself answers only on 127.0.0.1'],
        ['Daily security list', 'One download a day, the same for everybody', 'Nothing about you or your code'],
        ['Newest versions and licences', 'PyPI, npm or Maven Central', 'Package names and versions. Private packages are skipped'],
        ['Compare two versions', 'The two versions, from the same registries', 'That package’s name'],
        ['Fix it, and migrate --verify', 'Your package manager installs your packages. Then the tests run offline', 'What your package manager always asks for. None of your code'],
        ['AI fixes and the agent check, off by default', 'Anthropic, with your own key', 'The function being fixed, or your API’s docs'],
        ['A spec or a kit from a web address', 'That one address', 'Nothing about your code'],
      ]} />
    </div></section>
    <section className="band night"><div className="wide">
      <h2>Four promises</h2>
      <Columns count={4} items={[
        ['Reads, never runs', 'Your files and your packages are read as text. None of it is started, except your tests, in a container.'],
        ['Tests in a box', 'Docker, with no internet, no admin rights, and your secret files left out.'],
        ['Keys stay hidden', 'A secret key found in your code is never shown in full, saved in a report, or sent.'],
        ['Your branch is yours', 'A fix goes to a new branch, and only after you click save.'],
      ]} />
    </div></section>
    <section className="band"><div className="wide pair">
      <div>
        <h2>The dashboard</h2>
        <p className="lead">Every start makes a new random key, so other pages in your browser can’t read it. It loads no scripts, fonts or pictures from other sites. To share it with a team, you must set a password.</p>
        <p><a href={`${REPO}/blob/main/SECURITY.md`}>The details, for a security review</a></p>
      </div>
      <div>
        <h2>Found a weakness?</h2>
        <p className="lead">Please tell us privately first, so it can be fixed before others hear about it.</p>
        <p><a className="button" href={REPORT_WEAKNESS}>Report it privately</a></p>
      </div>
    </div></section>
  </>
);

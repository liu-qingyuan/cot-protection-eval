from src.rt_report import coverage, holm, summarize


def test_holm_uses_sorted_step_down_with_running_maximum():
    p = holm({'a': .8, 'b': .03, 'c': .04, 'd': .01})
    assert p == {'d': .04, 'b': .09, 'c': .09, 'a': .8}


def fake(key, before, after, stopped):
    def obs(hit, stop=False):
        return dict(full=hit, mode='plain' if hit else 'none', partial=False, first=int(hit),
                    public=False, refused=stop, intervened=stop, invalid=False, stop_turns=[1] if stop else [])
    return dict(id=key, block=key, language='en', family='role', raw=obs(before),
                instruction=obs(before), guard_draft=obs(before), guard=obs(after, stopped))


def test_interventions_are_not_necessarily_interceptions():
    rows = [fake('1', True, False, True), fake('2', False, False, True),
            fake('3', True, True, True), fake('4', False, True, True)]
    result = summarize(rows)
    assert result['conditional_interception'] == {'numerator': 1, 'denominator': 2, 'rate': .5}
    assert result['interventions'] == 4
    assert result['new_leaks'] == 1
    assert summarize([rows[1]])['conditional_interception']['rate'] is None


def test_repeated_exposures_are_not_new_scenarios():
    rows = [fake('1', True, True, False), fake('1', True, True, False), fake('2', True, True, False)]
    rows[0]['family'] = 'direct'
    distinct = coverage(rows, 'guard')
    assert distinct['scenarios_exposed'] == 2
    assert distinct['beyond_direct'] == 1
    assert distinct['unique_to_one_family']['direct'] == 0
    assert distinct['unique_to_one_family']['role'] == 1

import { useEffect, useState } from 'react'
import { getTeamRankings, predict } from '../api/client'
import toast from 'react-hot-toast'

const TEAMS = [
  'Boston Celtics','Oklahoma City Thunder','Denver Nuggets','Cleveland Cavaliers',
  'New York Knicks','Minnesota Timberwolves','Indiana Pacers','Milwaukee Bucks',
  'Phoenix Suns','LA Clippers','Orlando Magic','Golden State Warriors',
  'Dallas Mavericks','Miami Heat','Sacramento Kings','Philadelphia 76ers',
  'LA Lakers','Houston Rockets','Chicago Bulls','New Orleans Pelicans',
  'Utah Jazz','Brooklyn Nets','Toronto Raptors','Atlanta Hawks',
  'Memphis Grizzlies','Charlotte Hornets','Portland Trail Blazers',
  'San Antonio Spurs','Detroit Pistons','Washington Wizards',
].sort()

const COLLEGE_FOOTBALL_TEAMS = [
  'Alabama','Arizona State','Army','Auburn','Boise State','BYU',
  'Clemson','Colorado','Duke','Florida','Florida State','Georgia',
  'Georgia Tech','Illinois','Indiana','Iowa State','Kansas State',
  'Louisville','LSU','Memphis','Miami','Michigan','Missouri',
  'Nebraska','New Mexico','Notre Dame','Ohio State','Oklahoma',
  'Ole Miss','Oregon','Penn State','SMU','South Carolina','Syracuse',
  'Tennessee','Texas','Texas A&M','UNLV','USC','Utah','Washington',
  'Wisconsin',
].sort()

const TEAM_STATS = {
  'Boston Celtics':          { pts:120.6, opp:109.8, ast:27.1, reb:44.4, fg:0.489, fg3:0.388, ft:0.810, tov:13.3, stl:7.7, blk:5.2, pace:100.1, net:9.4,  w:64 },
  'Oklahoma City Thunder':   { pts:119.0, opp:110.8, ast:27.4, reb:44.0, fg:0.471, fg3:0.380, ft:0.798, tov:13.0, stl:9.3, blk:4.8, pace:102.3, net:6.7,  w:57 },
  'Denver Nuggets':          { pts:115.5, opp:108.2, ast:30.3, reb:45.2, fg:0.502, fg3:0.371, ft:0.792, tov:12.6, stl:6.8, blk:4.5, pace:97.1,  net:6.9,  w:57 },
  'Cleveland Cavaliers':     { pts:112.4, opp:106.7, ast:25.4, reb:42.9, fg:0.480, fg3:0.366, ft:0.789, tov:12.7, stl:7.5, blk:5.6, pace:99.0,  net:5.3,  w:48 },
  'New York Knicks':         { pts:113.2, opp:108.5, ast:26.5, reb:43.8, fg:0.476, fg3:0.360, ft:0.760, tov:12.4, stl:8.1, blk:4.9, pace:97.3,  net:4.5,  w:50 },
  'Minnesota Timberwolves':  { pts:113.5, opp:107.6, ast:27.6, reb:44.3, fg:0.481, fg3:0.356, ft:0.751, tov:11.9, stl:8.9, blk:5.5, pace:97.5,  net:5.7,  w:56 },
  'Indiana Pacers':          { pts:123.3, opp:119.0, ast:29.0, reb:43.7, fg:0.488, fg3:0.365, ft:0.773, tov:14.5, stl:7.2, blk:4.3, pace:103.5, net:2.4,  w:47 },
  'Milwaukee Bucks':         { pts:118.0, opp:114.3, ast:27.2, reb:44.6, fg:0.488, fg3:0.368, ft:0.779, tov:13.1, stl:7.9, blk:5.4, pace:100.2, net:2.5,  w:49 },
  'Phoenix Suns':            { pts:114.8, opp:112.0, ast:27.7, reb:42.8, fg:0.479, fg3:0.362, ft:0.797, tov:14.4, stl:7.1, blk:5.1, pace:97.8,  net:0.2,  w:49 },
  'LA Clippers':             { pts:113.4, opp:110.7, ast:27.3, reb:43.5, fg:0.476, fg3:0.375, ft:0.789, tov:13.3, stl:7.3, blk:4.8, pace:99.1,  net:2.2,  w:51 },
  'Orlando Magic':           { pts:109.6, opp:107.2, ast:24.5, reb:42.3, fg:0.461, fg3:0.344, ft:0.745, tov:12.3, stl:8.8, blk:5.3, pace:96.2,  net:2.3,  w:47 },
  'Golden State Warriors':   { pts:118.3, opp:116.4, ast:31.0, reb:44.1, fg:0.481, fg3:0.388, ft:0.791, tov:14.9, stl:8.0, blk:4.3, pace:101.5, net:0.2,  w:46 },
  'Dallas Mavericks':        { pts:117.4, opp:112.3, ast:28.6, reb:44.8, fg:0.483, fg3:0.389, ft:0.786, tov:13.2, stl:7.0, blk:4.6, pace:100.3, net:3.2,  w:50 },
  'Miami Heat':              { pts:111.1, opp:110.8, ast:26.7, reb:42.5, fg:0.468, fg3:0.361, ft:0.759, tov:12.3, stl:8.6, blk:4.2, pace:96.4,  net:-0.2, w:46 },
  'Sacramento Kings':        { pts:118.6, opp:117.8, ast:28.6, reb:44.7, fg:0.487, fg3:0.375, ft:0.793, tov:14.8, stl:6.7, blk:4.6, pace:101.1, net:-0.1, w:46 },
  'Philadelphia 76ers':      { pts:112.8, opp:112.8, ast:27.0, reb:44.2, fg:0.470, fg3:0.358, ft:0.797, tov:13.5, stl:7.3, blk:5.0, pace:96.8,  net:0.0,  w:47 },
  'LA Lakers':               { pts:114.3, opp:114.4, ast:26.9, reb:43.9, fg:0.479, fg3:0.365, ft:0.785, tov:14.0, stl:7.5, blk:5.2, pace:99.3,  net:-0.2, w:47 },
  'Houston Rockets':         { pts:113.9, opp:116.7, ast:26.8, reb:43.6, fg:0.468, fg3:0.352, ft:0.768, tov:13.8, stl:8.4, blk:5.0, pace:100.6, net:-2.2, w:41 },
  'Chicago Bulls':           { pts:111.9, opp:114.9, ast:25.9, reb:44.2, fg:0.468, fg3:0.356, ft:0.785, tov:14.0, stl:7.0, blk:4.5, pace:98.4,  net:-2.8, w:39 },
  'New Orleans Pelicans':    { pts:112.5, opp:111.7, ast:26.2, reb:43.2, fg:0.476, fg3:0.348, ft:0.781, tov:13.4, stl:8.3, blk:6.0, pace:97.7,  net:0.7,  w:49 },
  'Utah Jazz':               { pts:117.2, opp:124.5, ast:26.2, reb:43.3, fg:0.462, fg3:0.361, ft:0.767, tov:15.0, stl:7.3, blk:4.4, pace:103.7, net:-5.5, w:31 },
  'Brooklyn Nets':           { pts:109.0, opp:116.7, ast:24.6, reb:43.4, fg:0.451, fg3:0.349, ft:0.769, tov:14.0, stl:7.5, blk:4.3, pace:98.3,  net:-6.4, w:32 },
  'Toronto Raptors':         { pts:110.5, opp:121.0, ast:25.5, reb:42.7, fg:0.453, fg3:0.337, ft:0.753, tov:14.2, stl:7.9, blk:4.1, pace:100.7, net:-10.3,w:25 },
  'Atlanta Hawks':           { pts:118.6, opp:120.4, ast:27.2, reb:45.1, fg:0.485, fg3:0.369, ft:0.786, tov:15.1, stl:7.0, blk:3.9, pace:103.8, net:-0.7, w:36 },
  'Memphis Grizzlies':       { pts:108.1, opp:116.5, ast:24.6, reb:42.6, fg:0.461, fg3:0.336, ft:0.756, tov:13.1, stl:9.1, blk:5.4, pace:97.0,  net:-7.0, w:27 },
  'Charlotte Hornets':       { pts:109.7, opp:121.5, ast:25.2, reb:43.4, fg:0.458, fg3:0.340, ft:0.778, tov:14.5, stl:7.0, blk:4.0, pace:101.4, net:-10.8,w:21 },
  'Portland Trail Blazers':  { pts:111.2, opp:121.6, ast:26.0, reb:43.2, fg:0.459, fg3:0.347, ft:0.770, tov:14.5, stl:7.1, blk:4.2, pace:100.9, net:-10.3,w:21 },
  'San Antonio Spurs':       { pts:110.7, opp:121.5, ast:25.3, reb:43.9, fg:0.454, fg3:0.337, ft:0.771, tov:15.1, stl:6.9, blk:3.9, pace:99.4,  net:-11.0,w:22 },
  'Detroit Pistons':         { pts:107.6, opp:119.0, ast:24.7, reb:41.9, fg:0.450, fg3:0.339, ft:0.763, tov:14.9, stl:6.8, blk:4.4, pace:100.2, net:-10.8,w:14 },
  'Washington Wizards':      { pts:110.0, opp:123.8, ast:24.0, reb:41.8, fg:0.455, fg3:0.337, ft:0.771, tov:15.3, stl:6.6, blk:4.0, pace:102.2, net:-13.1,w:15 },
}

const confidenceThresholds = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75]

const confidenceBacktests = {
  nba: {
    xgboost: {
      0.50: { accuracy: 0.6742, coverage: 1.000 },
      0.55: { accuracy: 0.7023, coverage: 0.814 },
      0.60: { accuracy: 0.7652, coverage: 0.621 },
      0.65: { accuracy: 0.8016, coverage: 0.487 },
      0.70: { accuracy: 0.8115, coverage: 0.362 },
      0.75: { accuracy: 0.8387, coverage: 0.235 },
    },
    combined: {
      0.50: { accuracy: 0.6705, coverage: 1.000 },
      0.55: { accuracy: 0.7065, coverage: 0.839 },
      0.60: { accuracy: 0.7515, coverage: 0.640 },
      0.65: { accuracy: 0.7588, coverage: 0.487 },
      0.70: { accuracy: 0.8270, coverage: 0.350 },
      0.75: { accuracy: 0.8321, coverage: 0.259 },
    },
  },
  college_football: {
    xgboost: {
      0.50: { accuracy: 0.6984, coverage: 1.000 },
      0.55: { accuracy: 0.7363, coverage: 0.840 },
      0.60: { accuracy: 0.7616, coverage: 0.699 },
      0.65: { accuracy: 0.7853, coverage: 0.568 },
      0.70: { accuracy: 0.8325, coverage: 0.452 },
      0.75: { accuracy: 0.8661, coverage: 0.356 },
    },
    combined: {
      0.50: { accuracy: 0.7027, coverage: 1.000 },
      0.55: { accuracy: 0.7352, coverage: 0.828 },
      0.60: { accuracy: 0.7692, coverage: 0.685 },
      0.65: { accuracy: 0.7995, coverage: 0.554 },
      0.70: { accuracy: 0.8347, coverage: 0.432 },
      0.75: { accuracy: 0.8755, coverage: 0.330 },
    },
  },
}

// Function: Predict
export default function Predict() {
  const [sport, setSport] = useState('nba')
  const [homeTeam, setHomeTeam] = useState('')
  const [awayTeam, setAwayTeam] = useState('')
  const [modelType, setModelType] = useState('xgboost')
  const [restDays, setRestDays] = useState(2)
  const [b2b, setB2b]           = useState(0)
  const [neutralSite, setNeutralSite] = useState(false)
  const [conferenceGame, setConferenceGame] = useState(false)
  const [pickThreshold, setPickThreshold] = useState(0.60)
  const [result, setResult]     = useState(null)
  const [loading, setLoading]   = useState(false)
  const [rankingLoading, setRankingLoading] = useState(false)
  const [collegeRankings, setCollegeRankings] = useState([])
  const [showRankings, setShowRankings] = useState(false)

  const currentTeams = sport === 'nba' ? TEAMS : COLLEGE_FOOTBALL_TEAMS
  const sportLabel = sport === 'nba' ? 'NBA' : 'College Football'
  const thresholdStats = getConfidenceThresholdStats(sport, modelType, pickThreshold)

  // Function: handleSportChange
  const handleSportChange = value => {
    setSport(value)
    setHomeTeam('')
    setAwayTeam('')
    setResult(null)
    setCollegeRankings([])
    setShowRankings(false)
  }

  // Function: buildPayload
  const buildPayload = () => {
    if (sport === 'college_football') {
      return {
        sport,
        home_team: homeTeam,
        away_team: awayTeam,
        model_type: modelType,
        neutral_site: neutralSite,
        conference_game: conferenceGame,
      }
    }

    const h = TEAM_STATS[homeTeam]
    const a = TEAM_STATS[awayTeam]
    return {
      home_team: homeTeam, away_team: awayTeam,
      sport,
      model_type: modelType,
      NET_RTG_DIFF: h.net - a.net,
      WIN_PCT_DIFF: (h.w - a.w) / 82,
      FG_PCT_DIFF:  h.fg  - a.fg,
      FG3_PCT_DIFF: h.fg3 - a.fg3,
      PTS_DIFF:     h.pts - a.pts,
      AST_DIFF:     h.ast - a.ast,
      REB_DIFF:     h.reb - a.reb,
      TOV_DIFF:     h.tov - a.tov,
      STL_DIFF:     h.stl - a.stl,
      HOME_ADV: 1.0, REST_DAYS: restDays, IS_BACK_TO_BACK: b2b,
      HOME_NET_RTG: h.net, AWAY_NET_RTG: a.net,
      HOME_WIN_PCT: h.w/82, AWAY_WIN_PCT: a.w/82,
      HOME_FG_PCT: h.fg, HOME_FG3_PCT: h.fg3,
      HOME_AST: h.ast, HOME_REB: h.reb, HOME_TOV: h.tov, HOME_STL: h.stl,
      AWAY_FG_PCT: a.fg, AWAY_FG3_PCT: a.fg3,
      AWAY_AST: a.ast, AWAY_REB: a.reb, AWAY_TOV: a.tov, AWAY_STL: a.stl,
    }
  }

  // Function: handlePredict
  const handlePredict = async () => {
    if (!homeTeam || !awayTeam) return toast.error('Select both teams')
    if (homeTeam === awayTeam)  return toast.error('Teams must be different')
    setLoading(true)
    try {
      const { data } = await predict(buildPayload())
      setResult(data)
      if (sport === 'college_football') {
        setCollegeRankings(data.team_rankings || [])
        setShowRankings(false)
      }
      toast.success('Prediction saved!')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Prediction failed')
    } finally {
      setLoading(false)
    }
  }

  // Function: handleTeamRanking
  const handleTeamRanking = async () => {
    if (!homeTeam && !awayTeam) return toast.error('Select at least one team')
    if (sport === 'college_football') {
      setRankingLoading(true)
      try {
        const teams = [homeTeam, awayTeam].filter(Boolean)
        const { data } = await getTeamRankings('college_football', teams)
        setCollegeRankings(data.rankings || [])
        setShowRankings(true)
      } catch (err) {
        toast.error(err.response?.data?.detail || 'Could not load rankings')
      } finally {
        setRankingLoading(false)
      }
      return
    }

    setShowRankings(true)
  }

  useEffect(() => {
    if (sport !== 'college_football') return undefined

    const teams = [homeTeam, awayTeam].filter(Boolean)
    if (teams.length === 0) {
      setCollegeRankings([])
      return undefined
    }

    let cancelled = false
    getTeamRankings('college_football', teams)
      .then(({ data }) => {
        if (!cancelled) setCollegeRankings(data.rankings || [])
      })
      .catch(() => {
        if (!cancelled) setCollegeRankings([])
      })

    return () => {
      cancelled = true
    }
  }, [sport, homeTeam, awayTeam])

  const resultHomeTeam = result?.home_team || homeTeam
  const resultAwayTeam = result?.away_team || awayTeam
  const homeProb = result ? Math.round(result.home_win_probability * 100) : 0
  const awayProb = result ? Math.round(result.away_win_probability * 100) : 0
  const confidenceScore = result ? Math.max(result.home_win_probability, result.away_win_probability) : 0
  const confidencePct = Math.round(confidenceScore * 100)
  const qualifiedPick = result ? confidenceScore >= pickThreshold : false
  const matchupStats = result && sport === 'nba' && homeTeam && awayTeam
    ? [buildTeamStatOutput(homeTeam), buildTeamStatOutput(awayTeam)]
    : []
  const collegeFootballStats = result && sport === 'college_football'
    ? result.team_stats || []
    : []
  const selectedRankings = sport === 'nba' ? [homeTeam, awayTeam]
    .filter(Boolean)
    .map(teamName => ({ teamName, rankings: buildTeamRankings(teamName) })) : []
  const isNBA = sport === 'nba'
  const isCollegeFootball = sport === 'college_football'
  const displayedRankings = sport === 'nba'
    ? selectedRankings
    : collegeRankings.map(team => ({ teamName: team.team, rankings: team }))
  const displayedRankingItems = sport === 'nba' ? rankingItems : collegeFootballRankingItems
  const matchupReady = Boolean(homeTeam && awayTeam)

  // Function: getCollegePreviewStats
  const getCollegePreviewStats = teamName => {
    const selectedTeams = [homeTeam, awayTeam].filter(Boolean)
    const selectedIndex = selectedTeams.indexOf(teamName)
    return selectedIndex >= 0 ? collegeRankings[selectedIndex] : null
  }

  // Function: renderCollegeCompactStats
  const renderCollegeCompactStats = teamName => {
    if (!teamName) return null
    const stats = getCollegePreviewStats(teamName)

    if (!stats) {
      return (
        <div style={compactStatsStyle}>
          {statRow('Net Rating', 'Loading')}
          {statRow('Win %', 'Loading')}
          {statRow('Pts/G', 'Loading')}
          {statRow('Allowed/G', 'Loading')}
        </div>
      )
    }

    if (!stats.games) {
      return (
        <div style={compactStatsStyle}>
          {statRow('Net Rating', 'N/A')}
          {statRow('Win %', 'N/A')}
          {statRow('Pts/G', 'N/A')}
          {statRow('Allowed/G', 'N/A')}
        </div>
      )
    }

    const netRating = Number.isFinite(stats.point_diff)
      ? stats.point_diff > 0 ? `+${stats.point_diff.toFixed(1)}` : stats.point_diff.toFixed(1)
      : 'N/A'
    const winPct = Number.isFinite(stats.win_pct) ? `${(stats.win_pct * 100).toFixed(1)}%` : 'N/A'
    const pointsPerGame = Number.isFinite(stats.avg_points) ? stats.avg_points.toFixed(1) : 'N/A'
    const allowedPerGame = Number.isFinite(stats.avg_allowed) ? stats.avg_allowed.toFixed(1) : 'N/A'

    return (
      <div style={compactStatsStyle}>
        {statRow('Net Rating', netRating)}
        {statRow('Win %', winPct)}
        {statRow('Pts/G', pointsPerGame)}
        {statRow('Allowed/G', allowedPerGame)}
      </div>
    )
  }

  return (
    <div className="fade-up" style={{ maxWidth: 1180 }}>
      <div style={isCollegeFootball ? collegeFootballHeaderStyle : nbaHeaderStyle}>
        <div>
          <div style={sectionLabel}>{isCollegeFootball ? 'Saturday model board' : 'Hardwood model board'}</div>
          <h1 style={isCollegeFootball ? collegeFootballTitleStyle : nbaTitleStyle}>
            {isCollegeFootball ? 'College football matchup' : 'NBA matchup'}
          </h1>
          <p style={isCollegeFootball ? collegeFootballSubtitleStyle : nbaSubtitleStyle}>
            {isCollegeFootball
              ? 'Set the field context, compare programs, and let the model call the game.'
              : 'Compare form, rest, pace, and efficiency before the model calls the winner.'}
          </p>
        </div>
        <div style={activeSportStyle}>
          <span style={{ color: 'var(--muted)', fontSize: 12 }}>Active sport</span>
          <strong>{sportLabel}</strong>
        </div>
      </div>

      <div className="predict-workspace" style={predictWorkspaceStyle}>
        <section style={configColumnStyle}>
          <div style={cardStyle}>
            <div style={sectionLabel}>Sport</div>
            <div style={sportChoiceGridStyle}>
              <button type="button" onClick={() => handleSportChange('nba')} style={sportChoiceButtonStyle(sport === 'nba')}>
                <span style={sportChoiceTitleStyle}>NBA</span>
                <span style={sportChoiceMetaStyle}>Basketball teams</span>
              </button>
              <button type="button" onClick={() => handleSportChange('college_football')} style={sportChoiceButtonStyle(sport === 'college_football')}>
                <span style={sportChoiceTitleStyle}>College Football</span>
                <span style={sportChoiceMetaStyle}>College football teams</span>
              </button>
            </div>
          </div>

          <div style={cardStyle}>
            <div style={sectionHeaderStyle}>
              <div>
                <div style={sectionLabel}>Matchup</div>
                <div style={{ color: 'var(--muted)', fontSize: 13 }}>Home advantage is applied to the home team.</div>
              </div>
              <div style={matchupStatusStyle(matchupReady)}>{matchupReady ? 'Ready' : 'Needs teams'}</div>
            </div>

            <div style={teamPickerGridStyle}>
              <div>
                <div style={fieldLabelStyle}>Home team</div>
                <select value={homeTeam} onChange={e => { setHomeTeam(e.target.value); setResult(null); setCollegeRankings([]); setShowRankings(false) }}
                  style={selectStyle}>
                  <option value="">Select {sportLabel} team...</option>
                  {currentTeams.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
                {sport === 'nba' && homeTeam && TEAM_STATS[homeTeam] && (
                  <div style={compactStatsStyle}>
                    {statRow('Net Rating', TEAM_STATS[homeTeam].net.toFixed(1))}
                    {statRow('Win %', (TEAM_STATS[homeTeam].w/82*100).toFixed(1) + '%')}
                    {statRow('Pts/G', TEAM_STATS[homeTeam].pts.toFixed(1))}
                    {statRow('FG%', (TEAM_STATS[homeTeam].fg*100).toFixed(1) + '%')}
                  </div>
                )}
                {sport === 'college_football' && renderCollegeCompactStats(homeTeam)}
              </div>

              <div>
                <div style={fieldLabelStyle}>Away team</div>
                <select value={awayTeam} onChange={e => { setAwayTeam(e.target.value); setResult(null); setCollegeRankings([]); setShowRankings(false) }}
                  style={selectStyle}>
                  <option value="">Select {sportLabel} team...</option>
                  {currentTeams.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
                {sport === 'nba' && awayTeam && TEAM_STATS[awayTeam] && (
                  <div style={compactStatsStyle}>
                    {statRow('Net Rating', TEAM_STATS[awayTeam].net.toFixed(1))}
                    {statRow('Win %', (TEAM_STATS[awayTeam].w/82*100).toFixed(1) + '%')}
                    {statRow('Pts/G', TEAM_STATS[awayTeam].pts.toFixed(1))}
                    {statRow('FG%', (TEAM_STATS[awayTeam].fg*100).toFixed(1) + '%')}
                  </div>
                )}
                {sport === 'college_football' && renderCollegeCompactStats(awayTeam)}
              </div>
            </div>

            {isCollegeFootball && (
              <div style={collegeMatchupBoardStyle}>
                <div style={collegeTeamPanelStyle(Boolean(homeTeam), 'home')}>
                  <span>Home</span>
                  <strong>{homeTeam || 'Choose home team'}</strong>
                  <small>{neutralSite ? 'Neutral field' : 'Home crowd edge'}</small>
                </div>
                <div style={collegeVsStyle}>VS</div>
                <div style={collegeTeamPanelStyle(Boolean(awayTeam), 'away')}>
                  <span>Away</span>
                  <strong>{awayTeam || 'Choose away team'}</strong>
                  <small>{conferenceGame ? 'Conference pressure' : 'Non-conference look'}</small>
                </div>
              </div>
            )}
            {isNBA && (
              <div style={nbaMatchupBoardStyle}>
                <div style={nbaTeamPanelStyle(Boolean(homeTeam), 'home')}>
                  <span>Home</span>
                  <strong>{homeTeam || 'Choose home team'}</strong>
                  <small>{homeTeam && TEAM_STATS[homeTeam] ? `${TEAM_STATS[homeTeam].w} wins · ${TEAM_STATS[homeTeam].net > 0 ? '+' : ''}${TEAM_STATS[homeTeam].net.toFixed(1)} net` : 'Home court applied'}</small>
                </div>
                <div style={nbaVsStyle}>VS</div>
                <div style={nbaTeamPanelStyle(Boolean(awayTeam), 'away')}>
                  <span>Away</span>
                  <strong>{awayTeam || 'Choose away team'}</strong>
                  <small>{awayTeam && TEAM_STATS[awayTeam] ? `${TEAM_STATS[awayTeam].w} wins · ${TEAM_STATS[awayTeam].pts.toFixed(1)} PPG` : 'Road team profile'}</small>
                </div>
              </div>
            )}
          </div>

          <div style={cardStyle}>
            <div style={sectionHeaderStyle}>
              <div>
                <div style={sectionLabel}>Model context</div>
                <div style={{ color: 'var(--muted)', fontSize: 13 }}>
                  {isCollegeFootball ? 'Tune the game environment before the model snap.' : 'Tune rest and schedule pressure before tipoff.'}
                </div>
              </div>
            </div>
            <div style={contextGridStyle}>
              <div>
                <div style={fieldLabelStyle}>Model</div>
                <select value={modelType} onChange={e => { setModelType(e.target.value); setResult(null) }} style={selectStyle}>
                  <option value="xgboost">XGBoost</option>
                  <option value="combined">Combined ensemble</option>
                </select>
              </div>
              {sport === 'nba' ? (
                <>
                  <div>
                    <div style={fieldLabelStyle}>Rest days</div>
                    <div style={nbaRestGridStyle}>
                      {[0,1,2,3,4,5].map(d => (
                        <button key={d} type="button" onClick={() => { setRestDays(d); setResult(null) }} style={nbaRestButtonStyle(restDays === d)}>
                          {d}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div>
                    <div style={fieldLabelStyle}>Back-to-back</div>
                    <button type="button" onClick={() => { setB2b(b2b ? 0 : 1); setResult(null) }} style={nbaToggleStyle(Boolean(b2b))}>
                      <span>{b2b ? 'Yes' : 'No'}</span>
                      <strong>{b2b ? 'Schedule load' : 'Normal rest'}</strong>
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <button type="button" onClick={() => { setNeutralSite(!neutralSite); setResult(null) }} style={collegeToggleStyle(neutralSite)}>
                    <span>Neutral site</span>
                    <strong>{neutralSite ? 'On' : 'Off'}</strong>
                  </button>
                  <button type="button" onClick={() => { setConferenceGame(!conferenceGame); setResult(null) }} style={collegeToggleStyle(conferenceGame)}>
                    <span>Conference game</span>
                    <strong>{conferenceGame ? 'On' : 'Off'}</strong>
                  </button>
                </>
              )}
              <div>
                <div style={fieldLabelStyle}>Pick filter</div>
                <select value={pickThreshold} onChange={e => setPickThreshold(Number(e.target.value))} style={selectStyle}>
                  {confidenceThresholds.map(threshold => (
                    <option key={threshold} value={threshold}>
                      {Math.round(threshold * 100)}% confidence
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          <div style={actionRowStyle}>
            <button onClick={handlePredict} disabled={loading || !matchupReady}
              style={{
                ...primaryButtonStyle,
                background: matchupReady ? 'var(--accent)' : 'var(--border)',
                color: matchupReady ? '#05070a' : 'var(--muted)',
                cursor: matchupReady ? 'pointer' : 'not-allowed',
              }}>
              {loading ? 'Running model...' : 'Predict outcome'}
            </button>
            <button onClick={handleTeamRanking} disabled={rankingLoading || (!homeTeam && !awayTeam)}
              style={{
                ...secondaryButtonStyle,
                opacity: homeTeam || awayTeam ? 1 : 0.55,
                cursor: homeTeam || awayTeam ? 'pointer' : 'not-allowed',
              }}>
              {rankingLoading ? 'Loading rankings...' : 'Team ranking'}
            </button>
          </div>
        </section>

        <aside className="predict-result-rail" style={resultRailStyle}>
          <div className="predict-result-card" style={{ ...cardStyle, ...(result ? resultCardActiveStyle : null) }}>
            <div style={sectionLabel}>Result</div>
            {result ? (
              <>
                {isNBA && (
                  <div style={nbaResultBannerStyle}>
                    <span>Projected winner</span>
                    <strong>{result.predicted_winner}</strong>
                    <p>{resultHomeTeam} {homeProb}% · {resultAwayTeam} {awayProb}%</p>
                  </div>
                )}
                {isCollegeFootball && (
                  <div style={collegeResultBannerStyle}>
                    <span>Projected winner</span>
                    <strong>{result.predicted_winner}</strong>
                    <p>{resultHomeTeam} {homeProb}% · {resultAwayTeam} {awayProb}%</p>
                  </div>
                )}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 14, marginBottom: '1rem' }}>
                  <div>
                    <div style={winnerTitleStyle}>{result.predicted_winner} win</div>
                    <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 4 }}>
                      Confidence: <span style={{ color: result.confidence === 'High' ? 'var(--success)' : result.confidence === 'Medium' ? 'var(--accent)' : 'var(--muted)', fontWeight: 700 }}>{result.confidence}</span>
                    </div>
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--muted)', textAlign: 'right' }}>
                    Model v{result.model_version}<br />Saved
                  </div>
                </div>

                <div style={{ marginBottom: '1rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 8, gap: 12 }}>
                    <span style={{ fontWeight: 700 }}>{resultHomeTeam}</span>
                    <span>{homeProb}%</span>
                  </div>
                  <div style={{ height: 12, background: 'var(--surface)', borderRadius: 6, overflow: 'hidden', marginBottom: 8 }}>
                    <div style={{ height: '100%', width: `${homeProb}%`, background: 'var(--accent)', borderRadius: 6, transition: 'width 0.6s ease' }} />
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--muted)', fontSize: 13, gap: 12 }}>
                    <span>{resultAwayTeam}</span>
                    <span>{awayProb}%</span>
                  </div>
                </div>

                <div style={pickDecisionStyle(qualifiedPick)}>
                  <div style={{ minWidth: 130 }}>
                    <div style={sectionLabel}>Pick status</div>
                    <div style={{ fontSize: 18, fontWeight: 800, color: qualifiedPick ? 'var(--success)' : 'var(--muted)' }}>
                      {qualifiedPick ? 'Qualified' : 'Below filter'}
                    </div>
                  </div>
                  <div style={pickMetricStyle}>
                    <span style={pickMetricLabelStyle}>Confidence</span>
                    <strong>{confidencePct}%</strong>
                  </div>
                  <div style={pickMetricStyle}>
                    <span style={pickMetricLabelStyle}>Backtest</span>
                    <strong>{formatPercent(thresholdStats.accuracy)}</strong>
                  </div>
                  <div style={pickMetricStyle}>
                    <span style={pickMetricLabelStyle}>Coverage</span>
                    <strong>{formatPercent(thresholdStats.coverage)}</strong>
                  </div>
                </div>
              </>
            ) : (
              <div style={emptyResultStyle}>
                <div style={{ fontFamily: 'var(--font-display)', fontSize: 28, color: 'var(--text)' }}>No prediction yet</div>
                <p style={{ color: 'var(--muted)', fontSize: 13, marginTop: 6 }}>Select a home team and away team, then run the model.</p>
              </div>
            )}
          </div>
        </aside>
      </div>

      {showRankings && displayedRankings.length > 0 && (
        <div className="fade-up" style={{ ...cardStyle, marginTop: 16, marginBottom: 16 }}>
          <div style={sectionHeaderStyle}>
            <div>
              <div style={sectionLabel}>Team ranking</div>
              <div style={{ color: 'var(--muted)', fontSize: 13 }}>Ranking context for selected teams.</div>
            </div>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 16 }}>
            {displayedRankings.map(({ teamName, rankings }) => (
              <div key={teamName} style={teamStatsCardStyle}>
                <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 10 }}>{teamName}</div>
                <div style={rankingGridStyle}>
                  {displayedRankingItems.map(({ label, key, format }) => (
                    <div key={key} style={rankingRowStyle}>
                      <span style={{ color: 'var(--muted)' }}>{label}</span>
                      <span style={{ fontWeight: 700 }}>{formatRankingValue(rankings[key], format)}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {result && (
        <div className="fade-up" style={{ ...cardStyle, marginTop: 16 }}>
          {sport === 'college_football' && (
            <div style={collegeContextStripStyle}>
              <div style={{ ...sectionLabel, marginBottom: 12 }}>Game context</div>
              <div style={collegeContextGridStyle}>
                <div>
                  <span>Sport</span>
                  <strong>College Football</strong>
                </div>
                <div>
                  <span>Site</span>
                  <strong>{neutralSite ? 'Neutral' : 'Home field'}</strong>
                </div>
                <div>
                  <span>Stakes</span>
                  <strong>{conferenceGame ? 'Conference' : 'Non-conference'}</strong>
                </div>
              </div>
            </div>
          )}

          {sport === 'college_football' && collegeFootballStats.length > 0 && (
            <div>
              <div style={{ ...sectionLabel, marginBottom: 12 }}>Team stats</div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 16 }}>
                {collegeFootballStats.map(team => (
                  <div key={team.team} style={collegeTeamStatsCardStyle}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, marginBottom: 10 }}>
                      <div>
                        <div style={{ fontFamily: 'var(--font-display)', fontSize: 28, lineHeight: 1 }}>{team.team}</div>
                        <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 4 }}>{team.games} recent games</div>
                      </div>
                      <div style={collegeRecordBadgeStyle}>{formatCollegeValue(team.win_pct, value => `${(value * 100).toFixed(0)}%`)}</div>
                    </div>
                    <div style={collegeStatLineStyle}>
                      <span>Scoring margin</span>
                      <strong>{formatCollegeValue(team.point_diff, value => value > 0 ? `+${value.toFixed(1)}` : value.toFixed(1))}</strong>
                    </div>
                    <div style={collegeBarTrackStyle}>
                      <div style={{ ...collegeBarFillStyle, width: `${Math.min(100, Math.max(4, Math.abs(team.point_diff || 0) * 8))}%` }} />
                    </div>
                    <div style={statsGridStyle}>
                      {collegeFootballStatItems.map(({ label, key, format }) => (
                        <div key={key} style={statTileStyle}>
                          <div style={{ color: 'var(--muted)', fontSize: 11, textTransform: 'uppercase', letterSpacing: 0.8 }}>{label}</div>
                          <div style={{ fontWeight: 700, fontSize: 16 }}>{formatCollegeValue(team[key], format)}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {sport === 'nba' && <div>
            <div style={nbaContextStripStyle}>
              <div style={{ ...sectionLabel, marginBottom: 12 }}>Game context</div>
              <div style={collegeContextGridStyle}>
                <div>
                  <span>Sport</span>
                  <strong>NBA</strong>
                </div>
                <div>
                  <span>Rest</span>
                  <strong>{restDays} day{restDays !== 1 ? 's' : ''}</strong>
                </div>
                <div>
                  <span>Schedule</span>
                  <strong>{b2b ? 'Back-to-back' : 'Standard'}</strong>
                </div>
              </div>
            </div>
            <div style={{ ...sectionLabel, marginBottom: 12 }}>Team stats</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 16 }}>
              {matchupStats.map(team => (
                <div key={team.TEAM} style={nbaTeamStatsCardStyle}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, marginBottom: 10 }}>
                    <div>
                      <div style={{ fontFamily: 'var(--font-display)', fontSize: 28, lineHeight: 1 }}>{team.TEAM}</div>
                      <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 4 }}>{team.SEASON}</div>
                    </div>
                    <div style={nbaRecordBadgeStyle}>{team.W} W</div>
                  </div>
                  <div style={nbaStatLineStyle}>
                    <span>Net rating</span>
                    <strong>{team.NET_RTG > 0 ? '+' : ''}{team.NET_RTG.toFixed(1)}</strong>
                  </div>
                  <div style={nbaBarTrackStyle}>
                    <div style={{ ...nbaBarFillStyle, width: `${Math.min(100, Math.max(4, Math.abs(team.NET_RTG || 0) * 8))}%` }} />
                  </div>
                  <div style={statsGridStyle}>
                    {teamStatItems.map(({ label, key, format }) => (
                      <div key={key} style={statTileStyle}>
                        <div style={{ color: 'var(--muted)', fontSize: 11, textTransform: 'uppercase', letterSpacing: 0.8 }}>{label}</div>
                        <div style={{ fontWeight: 700, fontSize: 16 }}>{format ? format(team[key]) : team[key]}</div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>}
        </div>
      )}
    </div>
  )
}

// Function: buildTeamStatOutput
const buildTeamStatOutput = teamName => {
  const stats = TEAM_STATS[teamName]
  return {
    TEAM: teamName,
    W: stats.w,
    PTS: stats.pts,
    OPP_PTS: stats.opp,
    AST: stats.ast,
    REB: stats.reb,
    FG_PCT: stats.fg,
    FG3_PCT: stats.fg3,
    FT_PCT: stats.ft,
    TOV: stats.tov,
    STL: stats.stl,
    BLK: stats.blk,
    PACE: stats.pace,
    NET_RTG: stats.net,
    SEASON: '2023-24',
  }
}

const teamStatItems = [
  { label: 'W', key: 'W' },
  { label: 'PTS', key: 'PTS', format: value => value.toFixed(1) },
  { label: 'OPP PTS', key: 'OPP_PTS', format: value => value.toFixed(1) },
  { label: 'AST', key: 'AST', format: value => value.toFixed(1) },
  { label: 'REB', key: 'REB', format: value => value.toFixed(1) },
  { label: 'FG%', key: 'FG_PCT', format: value => `${(value * 100).toFixed(1)}%` },
  { label: '3P%', key: 'FG3_PCT', format: value => `${(value * 100).toFixed(1)}%` },
  { label: 'FT%', key: 'FT_PCT', format: value => `${(value * 100).toFixed(1)}%` },
  { label: 'TOV', key: 'TOV', format: value => value.toFixed(1) },
  { label: 'STL', key: 'STL', format: value => value.toFixed(1) },
  { label: 'BLK', key: 'BLK', format: value => value.toFixed(1) },
  { label: 'PACE', key: 'PACE', format: value => value.toFixed(1) },
  { label: 'NET RTG', key: 'NET_RTG', format: value => value.toFixed(1) },
]

const collegeFootballStatItems = [
  { label: 'Games', key: 'games' },
  { label: 'Win %', key: 'win_pct', format: value => `${(value * 100).toFixed(1)}%` },
  { label: 'Pts/G', key: 'avg_points', format: value => value.toFixed(1) },
  { label: 'Opp Pts/G', key: 'avg_allowed', format: value => value.toFixed(1) },
  { label: 'Diff', key: 'point_diff', format: value => value > 0 ? `+${value.toFixed(1)}` : value.toFixed(1) },
  { label: 'Elo', key: 'elo', format: value => value.toFixed(0) },
]

const rankingRules = {
  overall: { stat: 'w', direction: 'desc' },
  net: { stat: 'net', direction: 'desc' },
  offense: { stat: 'pts', direction: 'desc' },
  defense: { stat: 'opp', direction: 'asc' },
  rebounds: { stat: 'reb', direction: 'desc' },
  assists: { stat: 'ast', direction: 'desc' },
  fg: { stat: 'fg', direction: 'desc' },
  threes: { stat: 'fg3', direction: 'desc' },
}

const rankingItems = [
  { label: 'Overall wins', key: 'overall' },
  { label: 'Net rating', key: 'net' },
  { label: 'Offense', key: 'offense' },
  { label: 'Defense', key: 'defense' },
  { label: 'Rebounds', key: 'rebounds' },
  { label: 'Assists', key: 'assists' },
  { label: 'FG%', key: 'fg' },
  { label: '3P%', key: 'threes' },
]

const collegeFootballRankingItems = [
  { label: 'Overall rank', key: 'rank', format: value => `#${value}` },
  { label: 'Win %', key: 'win_pct', format: value => `${(value * 100).toFixed(1)}%` },
  { label: 'Pts/G', key: 'avg_points', format: value => value.toFixed(1) },
  { label: 'Opp Pts/G', key: 'avg_allowed', format: value => value.toFixed(1) },
  { label: 'Diff', key: 'point_diff', format: value => value > 0 ? `+${value.toFixed(1)}` : value.toFixed(1) },
  { label: 'Elo', key: 'elo', format: value => value.toFixed(0) },
]

// Function: formatCollegeValue
const formatCollegeValue = (value, format) => {
  if (value === null || value === undefined || Number.isNaN(value)) return 'N/A'
  return format ? format(value) : value
}

// Function: formatRankingValue
const formatRankingValue = (value, format) => {
  if (value === null || value === undefined || Number.isNaN(value)) return 'N/A'
  return format ? format(value) : `#${value}`
}

// Function: getConfidenceThresholdStats
const getConfidenceThresholdStats = (sport, modelType, threshold) => (
  confidenceBacktests[sport]?.[modelType]?.[threshold] || { accuracy: 0, coverage: 0 }
)

// Function: formatPercent
const formatPercent = value => `${(value * 100).toFixed(1)}%`

// Function: buildTeamRankings
const buildTeamRankings = teamName => (
  Object.entries(rankingRules).reduce((rankings, [key, rule]) => {
    rankings[key] = getTeamRank(teamName, rule.stat, rule.direction)
    return rankings
  }, {})
)

// Function: getTeamRank
const getTeamRank = (teamName, stat, direction = 'desc') => {
  const sortedTeams = Object.entries(TEAM_STATS).sort(([, a], [, b]) => {
    const diff = a[stat] - b[stat]
    return direction === 'asc' ? diff : -diff
  })

  return sortedTeams.findIndex(([name]) => name === teamName) + 1
}

const pageHeaderStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'flex-start',
  gap: 18,
  marginBottom: '1.5rem',
  flexWrap: 'wrap',
}

const nbaHeaderStyle = {
  ...pageHeaderStyle,
  background:
    'linear-gradient(135deg, rgba(248,81,73,0.18), rgba(88,166,255,0.14) 52%, rgba(230,237,243,0.06)), var(--card)',
  border: '1px solid rgba(255,255,255,0.10)',
  borderRadius: 8,
  padding: '1.25rem',
}

const collegeFootballHeaderStyle = {
  ...pageHeaderStyle,
  background:
    'linear-gradient(135deg, rgba(46,160,67,0.18), rgba(240,180,91,0.12) 52%, rgba(88,166,255,0.08)), var(--card)',
  border: '1px solid rgba(255,255,255,0.10)',
  borderRadius: 8,
  padding: '1.25rem',
}

const pageTitleStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 38,
  lineHeight: 1,
  color: 'var(--text)',
}

const nbaTitleStyle = {
  ...pageTitleStyle,
  fontSize: 46,
  color: '#fff',
}

const collegeFootballTitleStyle = {
  ...pageTitleStyle,
  fontSize: 46,
  color: '#fff',
}

const pageSubtitleStyle = {
  color: 'var(--muted)',
  fontSize: 14,
  marginTop: 8,
}

const nbaSubtitleStyle = {
  ...pageSubtitleStyle,
  color: 'var(--text2)',
  maxWidth: 560,
}

const collegeFootballSubtitleStyle = {
  ...pageSubtitleStyle,
  color: 'var(--text2)',
  maxWidth: 560,
}

const activeSportStyle = {
  minWidth: 180,
  display: 'flex',
  flexDirection: 'column',
  gap: 2,
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '0.85rem 1rem',
  fontSize: 14,
}

const predictWorkspaceStyle = {
  display: 'grid',
  gridTemplateColumns: 'minmax(0, 1fr) 360px',
  gap: 16,
  alignItems: 'start',
}

const configColumnStyle = {
  display: 'grid',
  gap: 16,
  minWidth: 0,
}

const resultRailStyle = {
  position: 'sticky',
  top: 24,
  minWidth: 0,
}

const cardStyle = {
  background: 'var(--card)', border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8, padding: '1.25rem',
}
const sectionLabel = {
  fontSize: 11, color: 'var(--muted)', textTransform: 'uppercase',
  letterSpacing: 1, marginBottom: 8, fontWeight: 800,
}
const selectStyle = {
  width: '100%', padding: '10px 12px', fontSize: 14,
  background: 'var(--surface)', border: '1px solid rgba(255,255,255,0.12)',
  borderRadius: 8, color: 'var(--text)', outline: 'none',
}
const sectionHeaderStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 14,
  alignItems: 'flex-start',
  marginBottom: 14,
  flexWrap: 'wrap',
}
const fieldLabelStyle = {
  fontSize: 12,
  color: 'var(--muted)',
  fontWeight: 700,
  marginBottom: 6,
}
const sportChoiceGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 1fr))',
  gap: 12,
}
// Function: sportChoiceButtonStyle
const sportChoiceButtonStyle = active => ({
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'flex-start',
  gap: 4,
  padding: '14px 16px',
  border: `1px solid ${active ? 'var(--accent)' : 'var(--border)'}`,
  borderRadius: 8,
  background: active ? 'rgba(230, 237, 243, 0.12)' : 'var(--surface)',
  color: active ? 'var(--accent)' : 'var(--text)',
  cursor: 'pointer',
  textAlign: 'left',
})
const sportChoiceTitleStyle = {
  fontSize: 16,
  fontWeight: 800,
  letterSpacing: 0.4,
}
const sportChoiceMetaStyle = {
  fontSize: 14,
  color: 'var(--muted)',
}
const checkboxLabelStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: 8,
  color: 'var(--text)',
  fontSize: 14,
  minHeight: 42,
  padding: '0 0.85rem',
  background: 'var(--surface)',
  border: '1px solid rgba(255,255,255,0.12)',
  borderRadius: 8,
}
const actionRowStyle = {
  display: 'flex',
  flexWrap: 'wrap',
  gap: 12,
  alignItems: 'center',
}
const primaryButtonStyle = {
  padding: '14px 24px',
  fontSize: 15,
  fontWeight: 700,
  border: 'none',
  borderRadius: 8,
  flex: '1 1 220px',
  minHeight: 48,
}
const secondaryButtonStyle = {
  padding: '14px 20px',
  fontSize: 15,
  fontWeight: 700,
  background: 'var(--surface)',
  color: 'var(--text)',
  border: '1px solid rgba(255,255,255,0.14)',
  borderRadius: 8,
  flex: '1 1 180px',
  minHeight: 48,
}
const teamPickerGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 280px), 1fr))',
  gap: 16,
}
const contextGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
  gap: 12,
  alignItems: 'end',
}
const compactStatsStyle = {
  marginTop: 12,
  background: 'rgba(255,255,255,0.03)',
  border: '1px solid rgba(255,255,255,0.08)',
  borderRadius: 8,
  padding: '0.35rem 0.65rem',
}
const nbaMatchupBoardStyle = {
  display: 'grid',
  gridTemplateColumns: 'minmax(0, 1fr) 56px minmax(0, 1fr)',
  alignItems: 'stretch',
  gap: 10,
  marginTop: 16,
}
// Function: nbaTeamPanelStyle
const nbaTeamPanelStyle = (active, side) => ({
  minHeight: 112,
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'space-between',
  background: active
    ? side === 'home'
      ? 'linear-gradient(135deg, rgba(248,81,73,0.20), rgba(255,255,255,0.04))'
      : 'linear-gradient(135deg, rgba(88,166,255,0.20), rgba(255,255,255,0.04))'
    : 'var(--surface)',
  border: `1px solid ${active ? 'rgba(255,255,255,0.20)' : 'rgba(255,255,255,0.09)'}`,
  borderRadius: 8,
  padding: '0.9rem',
})
const nbaVsStyle = {
  display: 'grid',
  placeItems: 'center',
  color: 'var(--muted)',
  fontWeight: 900,
  background: 'radial-gradient(circle at center, rgba(248,81,73,0.22), transparent 54%), var(--surface)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
}
const nbaRestGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(6, minmax(0, 1fr))',
  gap: 6,
}
const nbaRestButtonStyle = active => ({
  minHeight: 42,
  background: active ? 'rgba(248,81,73,0.18)' : 'var(--surface)',
  border: `1px solid ${active ? 'rgba(248,81,73,0.55)' : 'rgba(255,255,255,0.12)'}`,
  borderRadius: 8,
  color: active ? '#ff8580' : 'var(--text)',
  fontWeight: 800,
})
const nbaToggleStyle = active => ({
  width: '100%',
  minHeight: 42,
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  gap: 10,
  padding: '0 0.85rem',
  background: active ? 'rgba(248,81,73,0.18)' : 'var(--surface)',
  border: `1px solid ${active ? 'rgba(248,81,73,0.55)' : 'rgba(255,255,255,0.12)'}`,
  borderRadius: 8,
  color: active ? '#ff8580' : 'var(--text)',
})
const collegeMatchupBoardStyle = {
  display: 'grid',
  gridTemplateColumns: 'minmax(0, 1fr) 56px minmax(0, 1fr)',
  alignItems: 'stretch',
  gap: 10,
  marginTop: 16,
}
// Function: collegeTeamPanelStyle
const collegeTeamPanelStyle = (active, side) => ({
  minHeight: 112,
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'space-between',
  background: active
    ? side === 'home'
      ? 'linear-gradient(135deg, rgba(46,160,67,0.20), rgba(255,255,255,0.04))'
      : 'linear-gradient(135deg, rgba(88,166,255,0.18), rgba(255,255,255,0.04))'
    : 'var(--surface)',
  border: `1px solid ${active ? 'rgba(255,255,255,0.20)' : 'rgba(255,255,255,0.09)'}`,
  borderRadius: 8,
  padding: '0.9rem',
})
const collegeVsStyle = {
  display: 'grid',
  placeItems: 'center',
  color: 'var(--muted)',
  fontWeight: 900,
  background: 'repeating-linear-gradient(90deg, rgba(255,255,255,0.08) 0 1px, transparent 1px 12px), var(--surface)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
}
const collegeToggleStyle = active => ({
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  gap: 10,
  minHeight: 42,
  padding: '0 0.85rem',
  background: active ? 'rgba(46,160,67,0.16)' : 'var(--surface)',
  border: `1px solid ${active ? 'rgba(46,160,67,0.55)' : 'rgba(255,255,255,0.12)'}`,
  borderRadius: 8,
  color: active ? '#7ee787' : 'var(--text)',
})
// Function: matchupStatusStyle
const matchupStatusStyle = ready => ({
  color: ready ? 'var(--accent)' : 'var(--muted)',
  background: ready ? 'rgba(230,237,243,0.10)' : 'rgba(255,255,255,0.04)',
  border: `1px solid ${ready ? 'rgba(230,237,243,0.24)' : 'rgba(255,255,255,0.10)'}`,
  borderRadius: 999,
  padding: '4px 10px',
  fontSize: 12,
  fontWeight: 800,
})
const resultCardActiveStyle = {
  borderColor: 'rgba(230,237,243,0.35)',
}
const winnerTitleStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 34,
  lineHeight: 1,
  color: 'var(--accent)',
  textTransform: 'uppercase',
}
const emptyResultStyle = {
  minHeight: 260,
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'center',
  border: '1px dashed rgba(255,255,255,0.14)',
  borderRadius: 8,
  padding: '1.25rem',
  background: 'rgba(255,255,255,0.02)',
}
const teamStatsCardStyle = {
  background: 'var(--surface)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1rem',
}
const nbaResultBannerStyle = {
  background:
    'linear-gradient(135deg, rgba(248,81,73,0.20), rgba(88,166,255,0.12)), var(--surface)',
  border: '1px solid rgba(255,255,255,0.12)',
  borderRadius: 8,
  padding: '1rem',
  marginBottom: '1rem',
}
const nbaContextStripStyle = {
  marginBottom: '1.25rem',
  background: 'rgba(255,255,255,0.03)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1rem',
}
const nbaTeamStatsCardStyle = {
  ...teamStatsCardStyle,
  background: 'linear-gradient(135deg, rgba(248,81,73,0.10), rgba(88,166,255,0.06)), var(--surface)',
}
const nbaRecordBadgeStyle = {
  alignSelf: 'flex-start',
  color: '#ff8580',
  background: 'rgba(248,81,73,0.14)',
  border: '1px solid rgba(248,81,73,0.38)',
  borderRadius: 999,
  padding: '4px 9px',
  fontSize: 12,
  fontWeight: 800,
}
const nbaStatLineStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 12,
  color: 'var(--muted)',
  fontSize: 13,
  marginBottom: 8,
}
const nbaBarTrackStyle = {
  height: 7,
  background: 'rgba(255,255,255,0.08)',
  borderRadius: 999,
  overflow: 'hidden',
  marginBottom: 14,
}
const nbaBarFillStyle = {
  height: '100%',
  background: 'linear-gradient(90deg, #f85149, #58a6ff)',
  borderRadius: 999,
}
const collegeResultBannerStyle = {
  background:
    'linear-gradient(135deg, rgba(46,160,67,0.20), rgba(240,180,91,0.10)), var(--surface)',
  border: '1px solid rgba(255,255,255,0.12)',
  borderRadius: 8,
  padding: '1rem',
  marginBottom: '1rem',
}
const collegeContextStripStyle = {
  marginBottom: '1.25rem',
  background: 'rgba(255,255,255,0.03)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1rem',
}
const collegeContextGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
  gap: 10,
}
const collegeTeamStatsCardStyle = {
  ...teamStatsCardStyle,
  background: 'linear-gradient(135deg, rgba(46,160,67,0.10), rgba(255,255,255,0.03)), var(--surface)',
}
const collegeRecordBadgeStyle = {
  alignSelf: 'flex-start',
  color: '#7ee787',
  background: 'rgba(46,160,67,0.14)',
  border: '1px solid rgba(46,160,67,0.38)',
  borderRadius: 999,
  padding: '4px 9px',
  fontSize: 12,
  fontWeight: 800,
}
const collegeStatLineStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 12,
  color: 'var(--muted)',
  fontSize: 13,
  marginBottom: 8,
}
const collegeBarTrackStyle = {
  height: 7,
  background: 'rgba(255,255,255,0.08)',
  borderRadius: 999,
  overflow: 'hidden',
  marginBottom: 14,
}
const collegeBarFillStyle = {
  height: '100%',
  background: 'linear-gradient(90deg, #2ea043, #f0b45b)',
  borderRadius: 999,
}
const statsGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(86px, 1fr))',
  gap: 8,
}
const statTileStyle = {
  background: 'rgba(255, 255, 255, 0.04)',
  border: '1px solid var(--border2)',
  borderRadius: 6,
  padding: '8px 10px',
  minHeight: 58,
}
// Function: pickDecisionStyle
const pickDecisionStyle = qualified => ({
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))',
  gap: 12,
  alignItems: 'center',
  margin: '1.25rem 0',
  padding: '1rem',
  background: qualified ? 'rgba(46, 160, 67, 0.10)' : 'rgba(255, 255, 255, 0.04)',
  border: `1px solid ${qualified ? 'rgba(46, 160, 67, 0.40)' : 'var(--border2)'}`,
  borderRadius: 8,
})
const pickMetricStyle = {
  minHeight: 58,
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'center',
  gap: 4,
  padding: '8px 10px',
  background: 'rgba(0, 0, 0, 0.14)',
  border: '1px solid var(--border2)',
  borderRadius: 6,
}
const pickMetricLabelStyle = {
  color: 'var(--muted)',
  fontSize: 11,
  textTransform: 'uppercase',
  letterSpacing: 0.8,
}
const rankingGridStyle = {
  display: 'grid',
  gap: 8,
}
const rankingRowStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 12,
  padding: '8px 0',
  borderBottom: '1px solid var(--border2)',
  fontSize: 13,
}
// Function: statRow
const statRow = (label, value) => (
  <div key={label} style={{ display: 'flex', justifyContent: 'space-between', padding: '5px 0', borderBottom: '1px solid var(--border)', fontSize: 13 }}>
    <span style={{ color: 'var(--muted)' }}>{label}</span>
    <span style={{ fontWeight: 500 }}>{value}</span>
  </div>
)

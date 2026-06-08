import { TeamCard } from "@/components/cards/TeamCard";
import type { RankingRow } from "@/lib/api";
import type { UiOfficialTeam } from "@/lib/adapters";
import { formatGroupName } from "@/lib/formatters";

export function GroupTable({
  groupName,
  groupLabel,
  teams,
  ratings = []
}: {
  groupName: string;
  groupLabel?: string;
  teams: Array<string | UiOfficialTeam>;
  ratings?: RankingRow[];
}) {
  const lookup = new Map(ratings.map((row) => [row.model_team_name || row.team_name, row]));
  const displayGroup = groupLabel || formatGroupName(groupName);
  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-xl font-black text-white">{displayGroup}</h3>
        <span className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">4 selecciones</span>
      </div>
      <div className="grid gap-3">
        {teams.map((team) => {
          const teamName = typeof team === "string" ? team : team.teamName;
          const rating = lookup.get(teamName);
          return (
            <TeamCard
              key={teamName}
              team={teamName}
              group={displayGroup}
              fifaRank={(typeof team === "string" ? rating?.fifa_rank : team.fifaRank) ?? undefined}
              elo={(typeof team === "string" ? rating?.elo_rating : team.eloRating) ?? undefined}
              modelScore={(typeof team === "string" ? rating?.model_score_v3 : team.modelScore) ?? undefined}
              badges={typeof team !== "string" && team.isHost ? ["Anfitrion"] : []}
            />
          );
        })}
      </div>
    </div>
  );
}

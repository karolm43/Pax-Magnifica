import { useMemo } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { noteLocalRefresh } from "@/api/pushStatus";
import { post } from "@/api/useBoardEditor";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import type {
  PromiseData,
  PromiseTermsData,
  ProposalData,
  ProposalSideData,
} from "@/entities/data/types";

/* Promise cards and chat proposals (docs/rules/R47.md 47.9): what this viewer may see, and the requests. */

const NO_PROMISES: PromiseData[] = [];
const NO_PROPOSALS: ProposalData[] = [];
type Table = { opener: string; partner: string };
const NO_TABLES: Table[] = [];

/** Both lists and the open trading tables from web-data. A proposal that is missing here is closed (undone or dropped). */
export function useDealRecords(): { promises: PromiseData[]; proposals: ProposalData[]; tables: Table[] } {
  const gameId = useParams<{ mapid: string }>().mapid ?? DEFAULT_GAME_ID;
  const { data } = useGameState(gameId);
  return {
    promises: data?.promises ?? NO_PROMISES,
    proposals: data?.proposals ?? NO_PROPOSALS,
    tables: data?.transactionTables ?? NO_TABLES,
  };
}

type ProposalContent = { give: ProposalSideData; get: ProposalSideData; private: boolean };

/** The requests. A refused one refreshes too: the other side may have undone or answered meanwhile. */
export function useDealActions() {
  const queryClient = useQueryClient();
  return useMemo(() => {
    const send = async (path: string, body: Record<string, unknown>): Promise<void> => {
      try {
        await post(path, body);
      } finally {
        noteLocalRefresh();
        await Promise.all(
          ["playerData", "transactionState", "chat", "history"].map((key) =>
            queryClient.invalidateQueries({ queryKey: [key] }),
          ),
        );
      }
    };
    return {
      givePromise: (giver: string, holder: string, terms: PromiseTermsData, isPrivate: boolean) =>
        send("/promises/give", { giver_id: giver, holder_id: holder, ...terms, private: isPrivate }),
      closePromise: (holder: string, promiseId: number, result: "kept" | "broken") =>
        send("/promises/close", { holder_id: holder, promise_id: promiseId, result }),
      revealPromise: (holder: string, promiseId: number) =>
        send("/promises/reveal", { holder_id: holder, promise_id: promiseId }),
      createProposal: (author: string, recipient: string, content: ProposalContent) =>
        send("/proposals/create", { player_id: author, recipient_id: recipient, ...content }),
      changeProposal: (player: string, proposalId: number, content: ProposalContent) =>
        send("/proposals/change", { player_id: player, proposal_id: proposalId, ...content }),
      agreeProposal: (player: string, proposalId: number) =>
        send("/proposals/agree", { player_id: player, proposal_id: proposalId }),
      declineProposal: (player: string, proposalId: number) =>
        send("/proposals/decline", { player_id: player, proposal_id: proposalId }),
    };
  }, [queryClient]);
}

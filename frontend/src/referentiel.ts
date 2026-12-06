import { useQuery } from '@tanstack/react-query'
import { get } from './api'
import type { Referentiel } from './types'

/** Référentiel métier (postes, tableaux, paramètres) : fixe, chargé une seule fois. */
export const useReferentiel = () =>
  useQuery({ queryKey: ['referentiel'], queryFn: () => get<Referentiel>('/referentiel'), staleTime: Infinity })

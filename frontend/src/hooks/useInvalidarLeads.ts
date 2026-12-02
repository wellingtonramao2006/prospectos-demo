import { useQueryClient } from "@tanstack/react-query"

export function useInvalidarLeads() {
  const queryClient = useQueryClient()

  return () => {
    queryClient.invalidateQueries({ queryKey: ["leads"] })
    queryClient.invalidateQueries({ queryKey: ["metricas"] })
  }
}

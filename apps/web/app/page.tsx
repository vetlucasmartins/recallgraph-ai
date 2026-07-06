'use client'

import { useMemo } from 'react'

import { AnalystWorkspace } from '@/components/analyst-workspace'
import { createRecallGraphClient } from '@/lib/api'

export default function Page() {
  const client = useMemo(() => createRecallGraphClient(), [])

  return <AnalystWorkspace client={client} />
}

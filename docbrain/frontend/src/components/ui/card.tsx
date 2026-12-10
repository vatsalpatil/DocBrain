import * as React from 'react'
import { cn } from '@/lib/utils'

type D = React.HTMLAttributes<HTMLDivElement>
export const Card = ({ className, ...p }: D) => <div className={cn('rounded-lg border border-border bg-card shadow-sm', className)} {...p} />
export const CardHeader = ({ className, ...p }: D) => <div className={cn('px-4 pt-4 pb-2', className)} {...p} />
export const CardTitle = ({ className, ...p }: D) => <h3 className={cn('text-sm font-semibold', className)} {...p} />
export const CardContent = ({ className, ...p }: D) => <div className={cn('px-4 pb-4', className)} {...p} />

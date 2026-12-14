import { TanStackDevtools } from '@tanstack/react-devtools'
import { TanStackRouterDevtoolsPanel } from '@tanstack/react-router-devtools'

import TanStackQueryDevtools from '../tanstack-query/devtools'

/** Development-only devtools. Loaded lazily so production never ships them. */
export default function Devtools() {
	return (
		<TanStackDevtools
			config={{ position: 'bottom-right' }}
			plugins={[
				{
					name: 'Tanstack Router',
					render: <TanStackRouterDevtoolsPanel />,
				},
				TanStackQueryDevtools,
			]}
		/>
	)
}

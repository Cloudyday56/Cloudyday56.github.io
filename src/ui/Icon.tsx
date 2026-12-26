const PATHS = {
    play: <path d="M8 5.5v13l11-6.5z" fill="currentColor"/>,
    pause: <path d="M8 5.5v13M16 5.5v13" strokeWidth={3.5}/>,
    next: <path d="M9 5l7 7-7 7"/>,
    back: <path d="M15 5l-7 7 7 7"/>,
    close: <path d="M6 6l12 12M18 6L6 18"/>,
    moon: <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"/>,
    sun: (
        <>
            <circle cx={12} cy={12} r={4}/>
            <path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>
        </>
    ),
    music: (
        <>
            <path d="M9 17.5V5.5l10-2v12"/>
            <circle cx={6.5} cy={17.5} r={2.5}/>
            <circle cx={16.5} cy={15.5} r={2.5}/>
        </>
    ),
    page: <path d="M12 6.5C10 5 7 4.5 3.5 4.5v13c3.5 0 6.5 .5 8.5 2 2-1.5 5-2 8.5-2v-13c-3.5 0-6.5 .5-8.5 2zM12 6.5v13"/>,
    reset: <path d="M4 5v5h5M4.6 10A8 8 0 1 1 4 13.5"/>,
};

const Icon = ({name}: { name: keyof typeof PATHS }) => (
    <svg viewBox="0 0 24 24" className="h-5 w-5 shrink-0" fill="none" stroke="currentColor" strokeWidth={2.2}
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {PATHS[name]}
    </svg>
);

export default Icon;

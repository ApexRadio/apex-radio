/*
Apex Radio : plugin de sortie pour Kart Racing Pro (PiBoSo).

Le jeu appelle ces fonctions (interface officielle des plugins, version 9, données « krp » version 6) ; le plugin
recopie ce qu'il reçoit dans une mémoire partagée Windows « Local\ApexRadioKRP », qu'Apex Radio lit (krp.py).
Il ne fait rien d'autre : pas de réseau, pas de fichier, rien n'est renvoyé au jeu.

Installation : copier apexradio_krp64.dlo dans le dossier « plugins » de Kart Racing Pro.
Licence : GPL v3, comme Apex Radio.

Cohérence de lecture : « seq » est impair pendant une écriture ; le lecteur recommence si seq est impair ou a changé.
*/

#include <string.h>
#include <windows.h>

#define APEX_VERSION 1
#define MAX_ENTRIES 50

#pragma pack(push, 4)

typedef struct {
	int m_iRaceNum;
	char m_szName[64];
	char m_szKart[64];
	int m_iActive;        /* 1 = dans l'épreuve */
	int m_iState;         /* 1 = DNS; 2 = abandon; 3 = DSQ */
	int m_iBestLap;       /* ms */
	int m_iNumLaps;
	int m_iGap;           /* ms, écart au premier */
	int m_iGapLaps;
	int m_iPenalty;       /* ms */
	int m_iPit;           /* 1 = au stand */
	int m_iPos;           /* place au classement (1 = premier), 0 = inconnue */
	int m_iLastLap;       /* ms */
	int m_iLastLapNum;
	float m_fTrackPos;    /* 0..1 sur la ligne médiane */
	float m_fX, m_fY, m_fZ;
	float m_fYaw;
	float m_fSpeed;       /* m/s */
} ApexEntry_t;

typedef struct {
	int m_iVersion;
	volatile LONG m_iSeq;
	int m_iTick;           /* +1 à chaque appel de télémétrie */
	int m_iState;          /* 0 = rien; 1 = épreuve chargée; 2 = en piste; 3 = en piste et la simulation tourne */

	/* épreuve */
	char m_szDriver[100];
	char m_szKart[100];
	char m_szCategory[100];
	char m_szTrackName[100];
	char m_szTrackID[100];
	float m_fTrackLength;
	int m_iEventType;      /* 1 = essais libres; 2 = course; 4 = défi */
	int m_iMaxRPM;
	int m_iNumberOfGears;
	float m_fMaxFuel;
	float m_fEngineOptTemp;
	float m_afEngineAlarm[2];
	int m_iEngineCooling;

	/* séance */
	int m_iSession;
	int m_iSessionState;
	int m_iSessionLength;  /* ms, 0 = sans limite */
	int m_iSessionNumLaps;
	int m_iSessionTime;    /* ms, temps de séance écoulé */
	int m_iConditions;
	float m_fAirTemp;
	float m_fTrackTemp;
	char m_szSetup[100];

	/* ton kart */
	float m_fOnTrackTime;
	float m_fTrackPos;
	int m_iRPM;
	float m_fCylHeadTemp;
	float m_fWaterTemp;
	int m_iGear;
	float m_fFuel;
	float m_fSpeed;
	float m_afPos[3];
	float m_afAccel[3];    /* G, repère du châssis */
	float m_fYaw, m_fPitch, m_fRoll;
	float m_fSteer;        /* degrés, négatif = gauche */
	float m_fThrottle, m_fBrake, m_fFrontBrakes, m_fClutch;
	float m_afWheelSpeed[4];
	int m_aiWheelMaterial[4];

	/* tes tours */
	int m_iLapNum;
	int m_iLastLap;        /* ms */
	int m_iLastLapInvalid;
	int m_iLastLapPos;     /* 1 = meilleur tour */
	int m_iBestLap;        /* ms, ton meilleur tour valide */
	int m_iNumLapsRecorded;
	int m_iSplit;
	int m_iSplitTime;
	int m_iSplitBestDiff;
	int m_iSplitCount;

	/* dernière communication de la direction de course */
	int m_iCommCount;
	int m_iCommRaceNum;
	int m_iCommType;       /* 1 = changement d'état; 2 = pénalité */
	int m_iCommState;
	int m_iCommReason;
	int m_iCommOffence;
	int m_iCommPenType;
	int m_iCommPenTime;

	/* toutes les voitures */
	int m_iNumEntries;
	int m_iOverallBest;    /* ms, meilleur tour de la séance */
	int m_iOverallBestRaceNum;
	ApexEntry_t m_asEntries[MAX_ENTRIES];
} ApexKRP_t;

#pragma pack(pop)

/* ------------------------------------------------------------------ structures du jeu (krp.c de PiBoSo) */

typedef struct {
	char m_szDriverName[100];
	char m_szKartID[100];
	char m_szKartName[100];
	int m_iDriveType;
	int m_iNumberOfGears;
	int m_iMaxRPM;
	int m_iLimiter;
	int m_iShiftRPM;
	int m_iEngineCooling;
	float m_fEngineOptTemperature;
	float m_afEngineTemperatureAlarm[2];
	float m_fMaxFuel;
	char m_szCategory[100];
	char m_szDash[100];
	char m_szTrackID[100];
	char m_szTrackName[100];
	float m_fTrackLength;
	int m_iType;
} SPluginsKartEvent_t;

typedef struct {
	int m_iSession;
	int m_iSessionSeries;
	int m_iConditions;
	float m_fAirTemperature;
	float m_fTrackTemperature;
	char m_szSetupFileName[100];
} SPluginsKartSession_t;

typedef struct {
	int m_iRPM;
	float m_fCylinderHeadTemperature;
	float m_fWaterTemperature;
	int m_iGear;
	float m_fFuel;
	float m_fSpeedometer;
	float m_fPosX, m_fPosY, m_fPosZ;
	float m_fVelocityX, m_fVelocityY, m_fVelocityZ;
	float m_fAccelerationX, m_fAccelerationY, m_fAccelerationZ;
	float m_aafRot[3][3];
	float m_fYaw, m_fPitch, m_fRoll;
	float m_fYawVelocity, m_fPitchVelocity, m_fRollVelocity;
	float m_fInputSteer;
	float m_fInputThrottle;
	float m_fInputBrake;
	float m_fInputFrontBrakes;
	float m_fInputClutch;
	float m_afWheelSpeed[4];
	int m_aiWheelMaterial[4];
	float m_fSteerTorque;
} SPluginsKartData_t;

typedef struct {
	int m_iLapNum;
	int m_iInvalid;
	int m_iLapTime;
	int m_iPos;
} SPluginsKartLap_t;

typedef struct {
	int m_iSplit;
	int m_iSplitTime;
	int m_iBestDiff;
} SPluginsKartSplit_t;

typedef struct {
	int m_iType;
	char m_szName[100];
	char m_szTrackName[100];
	float m_fTrackLength;
} SPluginsRaceEvent_t;

typedef struct {
	int m_iRaceNum;
	char m_szName[100];
	char m_szKartName[100];
	char m_szKartShortName[100];
	char m_szCategory[100];
	int m_iUnactive;
	int m_iNumberOfGears;
	int m_iMaxRPM;
} SPluginsRaceAddEntry_t;

typedef struct {
	int m_iRaceNum;
} SPluginsRaceRemoveEntry_t;

typedef struct {
	int m_iSession;
	int m_iSessionSeries;
	int m_iGroup1, m_iGroup2;
	int m_iSessionState;
	int m_iSessionLength;
	int m_iSessionNumLaps;
	int m_iNumEntries;
	int m_aiEntries[50];
	int m_aiGrid[50];
	int m_iConditions;
	float m_fAirTemperature;
	float m_fTrackTemperature;
} SPluginsRaceSession_t;

typedef struct {
	int m_iSession;
	int m_iSessionSeries;
	int m_iSessionState;
	int m_iSessionLength;
} SPluginsRaceSessionState_t;

typedef struct {
	int m_iSession;
	int m_iSessionSeries;
	int m_iRaceNum;
	int m_iLapNum;
	int m_iInvalid;
	int m_iLapTime;
	int m_aiSplit[2];
	float m_fSpeed;
	int m_iBest;
} SPluginsRaceLap_t;

typedef struct {
	int m_iSession;
	int m_iSessionSeries;
	int m_iRaceNum;
	int m_iCommunication;
	int m_iState;
	int m_iReason;
	int m_iOffence;
	int m_iLap;
	int m_iType;
	int m_iTime;
} SPluginsRaceCommunication_t;

typedef struct {
	int m_iSession;
	int m_iSessionSeries;
	int m_iSessionState;
	int m_iSessionTime;
	int m_iNumEntries;
} SPluginsRaceClassification_t;

typedef struct {
	int m_iRaceNum;
	int m_iState;
	int m_iBestLap;
	float m_fBestSpeed;
	int m_iBestLapNum;
	int m_iNumLaps;
	int m_iGap;
	int m_iGapLaps;
	int m_iPenalty;
	int m_iPit;
} SPluginsRaceClassificationEntry_t;

typedef struct {
	int m_iRaceNum;
	float m_fPosX, m_fPosY, m_fPosZ;
	float m_fYaw;
	float m_fTrackPos;
} SPluginsRaceTrackPosition_t;

typedef struct {
	int m_iRaceNum;
	int m_iActive;
	int m_iRPM;
	int m_iGear;
	float m_fSpeedometer;
	float m_fSteer;
	float m_fThrottle;
	float m_fBrake;
} SPluginsRaceVehicleData_t;

/* ------------------------------------------------------------------ mémoire partagée */

static HANDLE g_hMap = NULL;
static ApexKRP_t *g_p = NULL;

static void copy_str(char *dst, const char *src, int n)
{
	if (!src) {
		dst[0] = 0;
		return;
	}
	strncpy(dst, src, n - 1);
	dst[n - 1] = 0;
}

static int begin(void)
{
	if (!g_p)
		return 0;
	InterlockedIncrement(&g_p->m_iSeq);
	return 1;
}

static void end(void)
{
	InterlockedIncrement(&g_p->m_iSeq);
}

static ApexEntry_t *entry(int race_num, int create)
{
	int i;
	for (i = 0; i < g_p->m_iNumEntries; i++)
		if (g_p->m_asEntries[i].m_iRaceNum == race_num)
			return &g_p->m_asEntries[i];
	if (!create || g_p->m_iNumEntries >= MAX_ENTRIES)
		return NULL;
	i = g_p->m_iNumEntries++;
	memset(&g_p->m_asEntries[i], 0, sizeof(ApexEntry_t));
	g_p->m_asEntries[i].m_iRaceNum = race_num;
	return &g_p->m_asEntries[i];
}

/* ------------------------------------------------------------------ interface du plugin */

__declspec(dllexport) char *GetModID(void)
{
	return "krp";
}

__declspec(dllexport) int GetModDataVersion(void)
{
	return 6;
}

__declspec(dllexport) int GetInterfaceVersion(void)
{
	return 9;
}

__declspec(dllexport) int Startup(char *_szSavePath)
{
	(void)_szSavePath;
	g_hMap = CreateFileMappingA(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, 0, sizeof(ApexKRP_t), "Local\\ApexRadioKRP");
	if (g_hMap) {
		g_p = (ApexKRP_t *)MapViewOfFile(g_hMap, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(ApexKRP_t));
		if (g_p) {
			memset(g_p, 0, sizeof(ApexKRP_t));
			g_p->m_iVersion = APEX_VERSION;
		}
	}
	return 1; /* 50 fois par seconde : assez pour le spotter */
}

__declspec(dllexport) void Shutdown(void)
{
	if (g_p) {
		g_p->m_iState = 0; /* Apex garde la mémoire ouverte : qu'il sache que le jeu est fermé */
		UnmapViewOfFile(g_p);
		g_p = NULL;
	}
	if (g_hMap) {
		CloseHandle(g_hMap);
		g_hMap = NULL;
	}
}

__declspec(dllexport) void EventInit(void *_pData, int _iDataSize)
{
	SPluginsKartEvent_t *e = (SPluginsKartEvent_t *)_pData;
	(void)_iDataSize;
	if (!e || !begin())
		return;
	copy_str(g_p->m_szDriver, e->m_szDriverName, 100);
	copy_str(g_p->m_szKart, e->m_szKartName, 100);
	copy_str(g_p->m_szCategory, e->m_szCategory, 100);
	copy_str(g_p->m_szTrackName, e->m_szTrackName, 100);
	copy_str(g_p->m_szTrackID, e->m_szTrackID, 100);
	g_p->m_fTrackLength = e->m_fTrackLength;
	g_p->m_iEventType = e->m_iType;
	g_p->m_iMaxRPM = e->m_iMaxRPM;
	g_p->m_iNumberOfGears = e->m_iNumberOfGears;
	g_p->m_fMaxFuel = e->m_fMaxFuel;
	g_p->m_fEngineOptTemp = e->m_fEngineOptTemperature;
	g_p->m_afEngineAlarm[0] = e->m_afEngineTemperatureAlarm[0];
	g_p->m_afEngineAlarm[1] = e->m_afEngineTemperatureAlarm[1];
	g_p->m_iEngineCooling = e->m_iEngineCooling;
	g_p->m_iBestLap = 0;
	g_p->m_iNumLapsRecorded = 0;
	if (g_p->m_iState < 1)
		g_p->m_iState = 1;
	end();
}

__declspec(dllexport) void EventDeinit(void)
{
	if (!begin())
		return;
	g_p->m_iState = 0;
	end();
}

__declspec(dllexport) void RunInit(void *_pData, int _iDataSize)
{
	SPluginsKartSession_t *s = (SPluginsKartSession_t *)_pData;
	(void)_iDataSize;
	if (!begin())
		return;
	if (s) {
		g_p->m_iSession = s->m_iSession;
		g_p->m_iConditions = s->m_iConditions;
		g_p->m_fAirTemp = s->m_fAirTemperature;
		g_p->m_fTrackTemp = s->m_fTrackTemperature;
		copy_str(g_p->m_szSetup, s->m_szSetupFileName, 100);
	}
	g_p->m_iState = 2;
	end();
}

__declspec(dllexport) void RunDeinit(void)
{
	if (!begin())
		return;
	g_p->m_iState = 1;
	end();
}

__declspec(dllexport) void RunStart(void)
{
	if (!begin())
		return;
	g_p->m_iState = 3;
	end();
}

__declspec(dllexport) void RunStop(void)
{
	if (!begin())
		return;
	if (g_p->m_iState == 3)
		g_p->m_iState = 2;
	end();
}

__declspec(dllexport) void RunLap(void *_pData, int _iDataSize)
{
	SPluginsKartLap_t *l = (SPluginsKartLap_t *)_pData;
	(void)_iDataSize;
	if (!l || !begin())
		return;
	g_p->m_iLapNum = l->m_iLapNum;
	g_p->m_iLastLap = l->m_iLapTime;
	g_p->m_iLastLapInvalid = l->m_iInvalid;
	g_p->m_iLastLapPos = l->m_iPos;
	if (!l->m_iInvalid && l->m_iLapTime > 0 && (g_p->m_iBestLap <= 0 || l->m_iLapTime < g_p->m_iBestLap))
		g_p->m_iBestLap = l->m_iLapTime;
	g_p->m_iNumLapsRecorded++;
	end();
}

__declspec(dllexport) void RunSplit(void *_pData, int _iDataSize)
{
	SPluginsKartSplit_t *sp = (SPluginsKartSplit_t *)_pData;
	(void)_iDataSize;
	if (!sp || !begin())
		return;
	g_p->m_iSplit = sp->m_iSplit;
	g_p->m_iSplitTime = sp->m_iSplitTime;
	g_p->m_iSplitBestDiff = sp->m_iBestDiff;
	g_p->m_iSplitCount++;
	end();
}

__declspec(dllexport) void RunTelemetry(void *_pData, int _iDataSize, float _fTime, float _fPos)
{
	SPluginsKartData_t *d = (SPluginsKartData_t *)_pData;
	int i;
	(void)_iDataSize;
	if (!d || !begin())
		return;
	g_p->m_iTick++;
	g_p->m_fOnTrackTime = _fTime;
	g_p->m_fTrackPos = _fPos;
	g_p->m_iRPM = d->m_iRPM;
	g_p->m_fCylHeadTemp = d->m_fCylinderHeadTemperature;
	g_p->m_fWaterTemp = d->m_fWaterTemperature;
	g_p->m_iGear = d->m_iGear;
	g_p->m_fFuel = d->m_fFuel;
	g_p->m_fSpeed = d->m_fSpeedometer;
	g_p->m_afPos[0] = d->m_fPosX;
	g_p->m_afPos[1] = d->m_fPosY;
	g_p->m_afPos[2] = d->m_fPosZ;
	g_p->m_afAccel[0] = d->m_fAccelerationX;
	g_p->m_afAccel[1] = d->m_fAccelerationY;
	g_p->m_afAccel[2] = d->m_fAccelerationZ;
	g_p->m_fYaw = d->m_fYaw;
	g_p->m_fPitch = d->m_fPitch;
	g_p->m_fRoll = d->m_fRoll;
	g_p->m_fSteer = d->m_fInputSteer;
	g_p->m_fThrottle = d->m_fInputThrottle;
	g_p->m_fBrake = d->m_fInputBrake;
	g_p->m_fFrontBrakes = d->m_fInputFrontBrakes;
	g_p->m_fClutch = d->m_fInputClutch;
	for (i = 0; i < 4; i++) {
		g_p->m_afWheelSpeed[i] = d->m_afWheelSpeed[i];
		g_p->m_aiWheelMaterial[i] = d->m_aiWheelMaterial[i];
	}
	end();
}

__declspec(dllexport) void RaceEvent(void *_pData, int _iDataSize)
{
	SPluginsRaceEvent_t *e = (SPluginsRaceEvent_t *)_pData;
	(void)_iDataSize;
	if (!e || !begin())
		return;
	g_p->m_iNumEntries = 0;
	g_p->m_iOverallBest = 0;
	g_p->m_iOverallBestRaceNum = 0;
	if (e->m_iType > 0) {
		g_p->m_iEventType = e->m_iType;
		copy_str(g_p->m_szTrackName, e->m_szTrackName, 100);
		g_p->m_fTrackLength = e->m_fTrackLength;
	}
	end();
}

__declspec(dllexport) void RaceDeinit(void)
{
	if (!begin())
		return;
	g_p->m_iNumEntries = 0;
	end();
}

__declspec(dllexport) void RaceAddEntry(void *_pData, int _iDataSize)
{
	SPluginsRaceAddEntry_t *a = (SPluginsRaceAddEntry_t *)_pData;
	ApexEntry_t *e;
	(void)_iDataSize;
	if (!a || !begin())
		return;
	e = entry(a->m_iRaceNum, 1);
	if (e) {
		copy_str(e->m_szName, a->m_szName, 64);
		copy_str(e->m_szKart, a->m_szKartName, 64);
		e->m_iActive = a->m_iUnactive ? 0 : 1;
	}
	end();
}

__declspec(dllexport) void RaceRemoveEntry(void *_pData, int _iDataSize)
{
	SPluginsRaceRemoveEntry_t *r = (SPluginsRaceRemoveEntry_t *)_pData;
	ApexEntry_t *e;
	(void)_iDataSize;
	if (!r || !begin())
		return;
	e = entry(r->m_iRaceNum, 0);
	if (e)
		e->m_iActive = 0;
	end();
}

__declspec(dllexport) void RaceSession(void *_pData, int _iDataSize)
{
	SPluginsRaceSession_t *s = (SPluginsRaceSession_t *)_pData;
	int i;
	(void)_iDataSize;
	if (!s || !begin())
		return;
	g_p->m_iSession = s->m_iSession;
	g_p->m_iSessionState = s->m_iSessionState;
	g_p->m_iSessionLength = s->m_iSessionLength;
	g_p->m_iSessionNumLaps = s->m_iSessionNumLaps;
	g_p->m_iConditions = s->m_iConditions;
	g_p->m_fAirTemp = s->m_fAirTemperature;
	g_p->m_fTrackTemp = s->m_fTrackTemperature;
	g_p->m_iSessionTime = 0;
	g_p->m_iOverallBest = 0;
	g_p->m_iOverallBestRaceNum = 0;
	g_p->m_iBestLap = 0;
	for (i = 0; i < g_p->m_iNumEntries; i++) {
		ApexEntry_t *e = &g_p->m_asEntries[i];
		e->m_iBestLap = e->m_iNumLaps = e->m_iGap = e->m_iGapLaps = e->m_iPenalty = e->m_iPit = 0;
		e->m_iPos = e->m_iLastLap = e->m_iLastLapNum = 0;
	}
	end();
}

__declspec(dllexport) void RaceSessionState(void *_pData, int _iDataSize)
{
	SPluginsRaceSessionState_t *s = (SPluginsRaceSessionState_t *)_pData;
	(void)_iDataSize;
	if (!s || !begin())
		return;
	g_p->m_iSession = s->m_iSession;
	g_p->m_iSessionState = s->m_iSessionState;
	g_p->m_iSessionLength = s->m_iSessionLength;
	end();
}

__declspec(dllexport) void RaceLap(void *_pData, int _iDataSize)
{
	SPluginsRaceLap_t *l = (SPluginsRaceLap_t *)_pData;
	ApexEntry_t *e;
	(void)_iDataSize;
	if (!l || !begin())
		return;
	e = entry(l->m_iRaceNum, 1);
	if (e) {
		e->m_iLastLap = l->m_iLapTime;
		e->m_iLastLapNum = l->m_iLapNum;
	}
	if (l->m_iBest == 2 && !l->m_iInvalid && l->m_iLapTime > 0) {
		g_p->m_iOverallBest = l->m_iLapTime;
		g_p->m_iOverallBestRaceNum = l->m_iRaceNum;
	}
	end();
}

__declspec(dllexport) void RaceSplit(void *_pData, int _iDataSize)
{
	(void)_pData;
	(void)_iDataSize;
}

__declspec(dllexport) void RaceSpeed(void *_pData, int _iDataSize)
{
	(void)_pData;
	(void)_iDataSize;
}

__declspec(dllexport) void RaceCommunication(void *_pData, int _iDataSize)
{
	SPluginsRaceCommunication_t *c = (SPluginsRaceCommunication_t *)_pData;
	(void)_iDataSize;
	if (!c || !begin())
		return;
	g_p->m_iCommCount++;
	g_p->m_iCommRaceNum = c->m_iRaceNum;
	g_p->m_iCommType = c->m_iCommunication;
	g_p->m_iCommState = c->m_iState;
	g_p->m_iCommReason = c->m_iReason;
	g_p->m_iCommOffence = c->m_iOffence;
	g_p->m_iCommPenType = c->m_iType;
	g_p->m_iCommPenTime = c->m_iTime;
	end();
}

__declspec(dllexport) void RaceClassification(void *_pData, int _iDataSize, void *_pArray, int _iElemSize)
{
	SPluginsRaceClassification_t *c = (SPluginsRaceClassification_t *)_pData;
	int i;
	(void)_iDataSize;
	if (!c || !begin())
		return;
	g_p->m_iSession = c->m_iSession;
	g_p->m_iSessionState = c->m_iSessionState;
	g_p->m_iSessionTime = c->m_iSessionTime;
	for (i = 0; i < g_p->m_iNumEntries; i++)
		g_p->m_asEntries[i].m_iPos = 0;
	if (_pArray && _iElemSize >= (int)sizeof(SPluginsRaceClassificationEntry_t)) {
		for (i = 0; i < c->m_iNumEntries && i < MAX_ENTRIES; i++) {
			SPluginsRaceClassificationEntry_t *r = (SPluginsRaceClassificationEntry_t *)((char *)_pArray + i * _iElemSize);
			ApexEntry_t *e = entry(r->m_iRaceNum, 1);
			if (!e)
				continue;
			e->m_iPos = i + 1;
			e->m_iState = r->m_iState;
			e->m_iBestLap = r->m_iBestLap;
			e->m_iNumLaps = r->m_iNumLaps;
			e->m_iGap = r->m_iGap;
			e->m_iGapLaps = r->m_iGapLaps;
			e->m_iPenalty = r->m_iPenalty;
			e->m_iPit = r->m_iPit;
		}
	}
	end();
}

__declspec(dllexport) void RaceTrackPosition(int _iNumVehicles, void *_pArray, int _iElemSize)
{
	int i;
	if (!_pArray || _iElemSize < (int)sizeof(SPluginsRaceTrackPosition_t) || !begin())
		return;
	for (i = 0; i < _iNumVehicles; i++) {
		SPluginsRaceTrackPosition_t *t = (SPluginsRaceTrackPosition_t *)((char *)_pArray + i * _iElemSize);
		ApexEntry_t *e = entry(t->m_iRaceNum, 1);
		if (!e)
			continue;
		e->m_fX = t->m_fPosX;
		e->m_fY = t->m_fPosY;
		e->m_fZ = t->m_fPosZ;
		e->m_fYaw = t->m_fYaw;
		e->m_fTrackPos = t->m_fTrackPos;
	}
	end();
}

__declspec(dllexport) void RaceVehicleData(void *_pData, int _iDataSize)
{
	SPluginsRaceVehicleData_t *v = (SPluginsRaceVehicleData_t *)_pData;
	ApexEntry_t *e;
	(void)_iDataSize;
	if (!v || !begin())
		return;
	e = entry(v->m_iRaceNum, 0);
	if (e && v->m_iActive)
		e->m_fSpeed = v->m_fSpeedometer;
	end();
}

// xinput1_3 proxy: strengthens and sustains vibration, passes everything else to Wine's xinput1_4
#include <windows.h>
#include <xinput.h>
#include <stdio.h>
#include <math.h>
static HMODULE self,real;static DWORD(WINAPI*pGet)(DWORD,XINPUT_STATE*),(WINAPI*pSet)(DWORD,XINPUT_VIBRATION*),(WINAPI*pCap)(DWORD,DWORD,XINPUT_CAPABILITIES*),(WINAPI*pBat)(DWORD,BYTE,void*),(WINAPI*pKey)(DWORD,DWORD,void*),(WINAPI*pEx)(DWORD,void*);
static void(WINAPI*pEn)(BOOL);static XINPUT_VIBRATION cur[4];static DWORD last[4];static double lo=25,ga=0.5,mx=100;static int lg=0,nlog=0;static char dir[MAX_PATH];
static INIT_ONCE once=INIT_ONCE_STATIC_INIT;static CRITICAL_SECTION cs;
static double rd(const char*k,double d,const char*f){char b[32],e[32];sprintf(e,"%g",d);GetPrivateProfileStringA("vibration",k,e,b,32,f);return atof(b);}
static BOOL CALLBACK init(INIT_ONCE*a,void*b,void**c){char f[MAX_PATH+40];InitializeCriticalSection(&cs);GetModuleFileNameA(self,dir,MAX_PATH);char*s=strrchr(dir,'\\');if(s)*s=0;sprintf(f,"%s\\vibration.ini",dir);
lo=rd("minimum",25,f);ga=rd("curve",0.5,f);mx=rd("maximum",100,f);lg=(int)rd("log",0,f);real=LoadLibraryA("xinput1_4.dll");
pGet=(void*)GetProcAddress(real,"XInputGetState");pSet=(void*)GetProcAddress(real,"XInputSetState");pCap=(void*)GetProcAddress(real,"XInputGetCapabilities");pBat=(void*)GetProcAddress(real,"XInputGetBatteryInformation");pKey=(void*)GetProcAddress(real,"XInputGetKeystroke");pEn=(void*)GetProcAddress(real,"XInputEnable");pEx=(void*)GetProcAddress(real,(LPCSTR)100);return TRUE;}
#define I InitOnceExecuteOnce(&once,init,0,0)
static WORD up(WORD v){if(!v)return 0;double r=(lo+(mx-lo)*pow(v/65535.0,ga))/100;if(r>1)r=1;if(r<0)r=0;return(WORD)(r*65535);}
DWORD WINAPI SetState(DWORD i,XINPUT_VIBRATION*v){I;if(i>3||!v)return pSet(i,v);XINPUT_VIBRATION o={up(v->wLeftMotorSpeed),up(v->wRightMotorSpeed)};EnterCriticalSection(&cs);
if(lg&&nlog<4000){char f[MAX_PATH+40];sprintf(f,"%s\\vibration.log",dir);FILE*h=fopen(f,"a");if(h){fprintf(h,"%lu %lu %u %u -> %u %u\n",GetTickCount(),i,v->wLeftMotorSpeed,v->wRightMotorSpeed,o.wLeftMotorSpeed,o.wRightMotorSpeed);fclose(h);nlog++;}}
cur[i]=o;last[i]=GetTickCount();DWORD r=pSet(i,&o);LeaveCriticalSection(&cs);return r;}
DWORD WINAPI GetState(DWORD i,XINPUT_STATE*s){I;if(i<4&&(cur[i].wLeftMotorSpeed||cur[i].wRightMotorSpeed)&&GetTickCount()-last[i]>400){EnterCriticalSection(&cs);last[i]=GetTickCount();if(cur[i].wLeftMotorSpeed)cur[i].wLeftMotorSpeed^=0x100;if(cur[i].wRightMotorSpeed)cur[i].wRightMotorSpeed^=0x100;pSet(i,&cur[i]);LeaveCriticalSection(&cs);}return pGet(i,s);}
DWORD WINAPI GetCaps(DWORD i,DWORD f,XINPUT_CAPABILITIES*c){I;return pCap(i,f,c);}
void WINAPI Enable(BOOL e){I;if(pEn)pEn(e);}
DWORD WINAPI DSound(DWORD i,GUID*a,GUID*b){if(a)memset(a,0,16);if(b)memset(b,0,16);return 0;}
DWORD WINAPI Battery(DWORD i,BYTE t,void*b){I;return pBat(i,t,b);}
DWORD WINAPI Key(DWORD i,DWORD r,void*k){I;return pKey(i,r,k);}
DWORD WINAPI GetEx(DWORD i,void*s){I;return pEx?pEx(i,s):pGet(i,s);}
BOOL WINAPI DllMain(HINSTANCE h,DWORD r,void*x){if(r==1){self=h;DisableThreadLibraryCalls(h);}return TRUE;}

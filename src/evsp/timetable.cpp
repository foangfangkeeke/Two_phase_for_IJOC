#include "day.hpp"
// EC.6 uses the timetable alone. This is separate from presolve on fixed roads.
int main()try{
    ofstream detail("H_by_route.csv"),summary("H.csv");
    detail<<setprecision(17)<<"case,route,buses,E,W,P,day,window,capacity,H_r\n";
    summary<<setprecision(17)<<"case,H\n";
    for(int n:{3,12,28})for(int f:{10,20,50}){
        string name="R"+to_string(n)+"-F"+to_string(f);
        Day d(n,f,false);
        double H=0,p=d.rate*d.eta;
        for(auto& line:d.lines){
            map<int,IV> departures,available;
            IV times;
            double E=0,W=0,P=0,minBack=1e20,minEnergy=1e20;
            int delta=100000;
            for(int i:line.trips){
                auto& t=d.t.at(i);
                departures[t.start()].push_back(t.dep());
                available[t.end()].push_back(t.ready());
                times.push_back(t.dep());
                delta=min(delta,t.ready()-t.dep());
                double energy=0,charge=0;
                for(int k=0;k<countOf(t.s)-1;k++){
                    energy+=d.perkm*d.km.at(t.edge(k));
                    if(d.price.count(t.edge(k)))charge+=d.wrate*d.eff*t.minutes(k);
                }
                E+=energy;W+=charge;minEnergy=min(minEnergy,energy-charge);
            }
            int buses=0;
            auto by=[](const IV& v,int t){return int(upper_bound(v.begin(),v.end(),t)-v.begin());};
            for(auto& [s,v]:departures){
                auto& a=available.at(s);sort(a.begin(),a.end());sort(v.begin(),v.end());
                int m=0;
                for(int t:v)m=max(m,by(v,t)-by(a,t));
                int h=m+countOf(a)-countOf(v);
                buses+=m;
                if(m)E+=m*d.out.at(s);
                if(h){E+=h*d.back.at(s);minBack=min(minBack,d.back.at(s));}
                if(d.stations.count(s)){
                    int minutes=(countOf(v)-m)*windowMin;
                    for(int t=v.front()-windowMin;t<v.back();t++)
                        minutes-=max(0,by(v,t+windowMin)-by(a,t)-m);
                    P+=p*minutes+(m?m*d.out.at(s):0.);
                }
            }
            require(buses==line.fleet,"terminal fleet count");
            sort(times.begin(),times.end());
            double day=max(0.,E-P-W)/(buses*d.band),win=0;
            for(int j=0;j*buses<countOf(times);j++){
                int span=100000,tail=0;
                for(int k=j*buses;k<countOf(times);k++){
                    tail=times[k]-times[k-j*buses];span=min(span,tail);
                }
                auto need=[&](int x,double last){
                    return ((j+1)*minEnergy+last-p*min(j*windowMin,max(0,x-j*delta)))/d.band;
                };
                win=max({win,need(span,0),need(tail,minBack)});
            }
            double best=1e30;int capacity=0;
            for(int k=d.minB;k<=d.maxB;k+=step)if(k+1e-8>=max(day,win)){
                double start=min(E,buses*k*d.band),mid=E-start,dwc=max(0.,mid-P);
                double cost=k*d.bat*buses+start*d.night/d.eta+(mid-dwc)*d.day/d.eta+dwc*d.day/d.eff;
                if(cost<best){best=cost;capacity=k;}
            }
            require(capacity>0,"empty set of batteries");H+=best;
            detail<<name<<','<<line.name<<','<<buses<<','<<E<<','<<W<<','<<P<<','<<day<<','<<win<<','<<capacity<<','<<best<<'\n';
        }
        summary<<name<<','<<H<<'\n';
    }
    require(detail.good()&&summary.good(),"cannot write H");
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}

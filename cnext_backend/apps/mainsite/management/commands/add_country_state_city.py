from django.core.management.base import BaseCommand, CommandError
from mainsite.models import Country,States,Cities,CityStates,Location
from datetime import datetime

class Command(BaseCommand):
    def handle(self, *args, **options):
        countries = ['Ukraine','Georgia']
        for country in countries:
            c_obj = Country.objects.filter(name=country)
            if c_obj.exists():
                print(f"Country - {country} already exsists!")
                
            else:
                obj=Country.objects.create(
                    name=country,
                    status='published',
                    seo_name=country
                )
                print(f"Country - {country} with id = {obj.id} added!.")
        
        location_data = [('Svitlovodsk', 'No', 'Kirovohrad', 'Ukraine'), ('Synelnykove', 'No', 'Dnipro\xadpetrovsk', 'Ukraine'), ('Talne', 'No', 'Cherkasy', 'Ukraine'), ('Tarashcha', 'No', 'Kyiv', 'Ukraine'), ('Tatarbunary', 'No', 'Odesa', 'Ukraine'), ('Tavriisk', 'No', 'Kherson', 'Ukraine'), ('Teplodar', 'No', 'Odesa', 'Ukraine'), ('Terebovlia', 'No', 'Ternopil', 'Ukraine'), ('Ternivka', 'No', 'Dnipro\xadpetrovsk', 'Ukraine'), ('Ternopil', 'Yes', 'Ternopil', 'Ukraine'), ('Tetiiv', 'No', 'Kyiv', 'Ukraine'), ('Tiachiv', 'No', 'Zakarpattia', 'Ukraine'), ('Tlumach', 'No', 'Ivano-Frankivsk', 'Ukraine'), ('Tokmak', 'No', 'Zaporizhzhia', 'Ukraine'), ('Toretsk', 'No', 'Donetsk', 'Ukraine'), ('Trostianets', 'No', 'Sumy', 'Ukraine'), ('Truskavets', 'No', 'Lviv', 'Ukraine'), ('Tulchyn', 'No', 'Vinnytsia', 'Ukraine'), ('Turka', 'No', 'Lviv', 'Ukraine'), ('Tysmenytsia', 'No', 'Ivano-Frankivsk', 'Ukraine'), ('Uhniv', 'No', 'Lviv', 'Ukraine'), ('Ukrainka', 'No', 'Kyiv', 'Ukraine'), ('Ukrainsk', 'No', 'Donetsk', 'Ukraine'), ('Uman', 'No', 'Cherkasy', 'Ukraine'), ('Ustyluh', 'No', 'Volyn', 'Ukraine'), ('Uzhhorod', 'No', 'Zakarpattia', 'Ukraine'), ('Uzyn', 'No', 'Kyiv', 'Ukraine'), ('Vakhrusheve', 'No', 'Luhansk', 'Ukraine'), ('Valky', 'No', 'Kharkiv', 'Ukraine'), ('Varash', 'No', 'Rivne', 'Ukraine'), ('Vashkivtsi', 'No', 'Chernivtsi', 'Ukraine'), ('Vasylivka', 'No', 'Zaporizhzhia', 'Ukraine'), ('Vasylkiv', 'No', 'Kyiv', 'Ukraine'), ('Vatutine', 'No', 'Cherkasy', 'Ukraine'), ('Velyki Mosty', 'No', 'Lviv', 'Ukraine'), ('Verkhivtseve', 'No', 'Dnipro\xadpetrovsk', 'Ukraine'), ('Verkhnodniprovsk', 'No', 'Dnipro\xadpetrovsk', 'Ukraine'), ('Vilniansk', 'No', 'Zaporizhzhia', 'Ukraine'), ('Vilnohirsk', 'No', 'Dnipro\xadpetrovsk', 'Ukraine'), ('Vinnytsia', 'Yes', 'Vinnytsia', 'Ukraine'), ('Volnovakha', 'No', 'Donetsk', 'Ukraine'), ('Volochysk', 'No', 'Khmelnytskyi', 'Ukraine'), ('Volodymyr', 'No', 'Volyn', 'Ukraine'), ('Vorozhba', 'No', 'Sumy', 'Ukraine'), ('Vovchansk', 'No', 'Kharkiv', 'Ukraine'), ('Voznesensk', 'No', 'Mykolaiv', 'Ukraine'), ('Vuhledar', 'No', 'Donetsk', 'Ukraine'), ('Vuhlehirsk', 'No', 'Donetsk', 'Ukraine'), ('Vylkove', 'No', 'Odesa', 'Ukraine'), ('Vynnyky', 'No', 'Lviv', 'Ukraine'), ('Vynohradiv', 'No', 'Zakarpattia', 'Ukraine'), ('Vyshhorod', 'No', 'Kyiv', 'Ukraine'), ('Vyshneve', 'No', 'Kyiv', 'Ukraine'), ('Vyzhnytsia', 'No', 'Chernivtsi', 'Ukraine'), ('Yahotyn', 'No', 'Kyiv', 'Ukraine'), ('Yalta', 'No', 'Crimea', 'Ukraine'), ('Yampil', 'No', 'Vinnytsia', 'Ukraine'), ('Yaremche', 'No', 'Ivano-Frankivsk', 'Ukraine'), ('Yasynuvata', 'No', 'Donetsk', 'Ukraine'), ('Yavoriv', 'No', 'Lviv', 'Ukraine'), ('Yenakiieve', 'No', 'Donetsk', 'Ukraine'), ('Yevpatoria', 'No', 'Crimea', 'Ukraine'), ('Yunokomunarivsk', 'No', 'Donetsk', 'Ukraine'), ('Yuzhne', 'No', 'Odesa', 'Ukraine'), ('Yuzhnoukrainsk', 'No', 'Mykolaiv', 'Ukraine'), ('Zalishchyky', 'No', 'Ternopil', 'Ukraine'), ('Zalizne', 'No', 'Donetsk', 'Ukraine'), ('Zaporizhzhia', 'Yes', 'Zaporizhzhia', 'Ukraine'), ('Zastavna', 'No', 'Chernivtsi', 'Ukraine'), ('Zavodske', 'No', 'Poltava', 'Ukraine'), ('Zbarazh', 'No', 'Ternopil', 'Ukraine'), ('Zboriv', 'No', 'Ternopil', 'Ukraine'), ('Zdolbuniv', 'No', 'Rivne', 'Ukraine'), ('Zelenodolsk', 'No', 'Dnipro\xadpetrovsk', 'Ukraine'), ('Zhashkiv', 'No', 'Cherkasy', 'Ukraine'), ('Zhdanivka', 'No', 'Donetsk', 'Ukraine'), ('Zhmerynka', 'No', 'Vinnytsia', 'Ukraine'), ('Zhovkva', 'No', 'Lviv', 'Ukraine'), ('Zhovti Vody', 'No', 'Dnipro\xadpetrovsk', 'Ukraine'), ('Zhydachiv', 'No', 'Lviv', 'Ukraine'), ('Zhytomyr', 'Yes', 'Zhytomyr', 'Ukraine'), ('Zinkiv', 'No', 'Poltava', 'Ukraine'), ('Zmiiv', 'No', 'Kharkiv', 'Ukraine'), ('Znamianka', 'No', 'Kirovohrad', 'Ukraine'), ('Zolochiv', 'No', 'Lviv', 'Ukraine'), ('Zolote', 'No', 'Luhansk', 'Ukraine'), ('Zolotonosha', 'No', 'Cherkasy', 'Ukraine'), ('Zorynsk', 'No', 'Luhansk', 'Ukraine'), ('Zuhres', 'No', 'Donetsk', 'Ukraine'), ('Zvenyhorodka', 'No', 'Cherkasy', 'Ukraine'), ('Zviahel', 'No', 'Zhytomyr', 'Ukraine'), ('Zymohiria', 'No', 'Luhansk', 'Ukraine'), ('Abasha', 'No', 'Samegrelo-Zemo Svaneti', 'Georgia'), ('Akhalkalaki', 'No', 'Samtskhe-Javakheti', 'Georgia'), ('Akhaltsikhe', 'No', 'Samtskhe-Javakheti', 'Georgia'), ('Akhmeta', 'No', 'Kakheti', 'Georgia'), ('Ambrolauri', 'No', 'Racha-Lechkhumi and Kvemo Svaneti', 'Georgia'), ('Baghdati', 'No', 'Imereti', 'Georgia'), ('Batumi', 'No', 'Adjara', 'Georgia'), ('Bolnisi', 'No', 'Kvemo Kartli', 'Georgia'), ('Borjomi', 'No', 'Samtskhe-Javakheti', 'Georgia'), ('Chiatura', 'No', 'Imereti', 'Georgia'), ('Dedoplistsqaro', 'No', 'Kakheti', 'Georgia'), ('Dmanisi', 'No', 'Kvemo Kartli', 'Georgia'), ('Dusheti', 'No', 'Mtskheta-Mtianeti', 'Georgia'), ('Gagra', 'No', 'Gagra District', 'Georgia'), ('Gali', 'No', 'Gali District', 'Georgia'), ('Gardabani', 'No', 'Kvemo Kartli', 'Georgia'), ('Gori', 'No', 'Shida Kartli', 'Georgia'), ('Gudauta', 'No', 'Gudauta District', 'Georgia'), ('Gulripshi', 'No', 'Gulripshi District', 'Georgia'), ('Gurjaani', 'No', 'Kakheti', 'Georgia'), ('Jvari', 'No', 'Samegrelo-Zemo Svaneti', 'Georgia'), ('Kareli', 'No', 'Shida Kartli', 'Georgia'), ('Kaspi', 'No', 'Shida Kartli', 'Georgia'), ('Khashuri', 'No', 'Shida Kartli', 'Georgia'), ('Khobi', 'No', 'Samegrelo-Zemo Svaneti', 'Georgia'), ('Khoni', 'No', 'Imereti', 'Georgia'), ('Kobuleti', 'No', 'Adjara', 'Georgia'), ('Kutaisi', 'No', 'Imereti', 'Georgia'), ('Kvareli', 'No', 'Kakheti', 'Georgia'), ('Lagodekhi', 'No', 'Kakheti', 'Georgia'), ('Lanchkhuti', 'No', 'Guria', 'Georgia'), ('Marneuli', 'No', 'Kvemo Kartli', 'Georgia'), ('Martvili', 'No', 'Samegrelo-Zemo Svaneti', 'Georgia'), ('Mtskheta', 'No', 'Mtskheta-Mtianeti', 'Georgia'), ('New Athos', 'No', 'Gudauta District', 'Georgia'), ('Ninotsminda', 'No', 'Samtskhe-Javakheti', 'Georgia'), ('Ochamchire', 'No', 'Ochamchire District', 'Georgia'), ('Oni', 'No', 'Racha-Lechkhumi and Kvemo Svaneti', 'Georgia'), ('Ozurgeti', 'No', 'Guria', 'Georgia'), ('Pitsunda', 'No', 'Gagra District', 'Georgia'), ('Poti', 'No', 'Samegrelo-Zemo Svaneti', 'Georgia'), ('Rustavi', 'No', 'Kvemo Kartli', 'Georgia'), ('Sachkhere', 'No', 'Imereti', 'Georgia'), ('Sagarejo', 'No', 'Kakheti', 'Georgia'), ('Samtredia', 'No', 'Imereti', 'Georgia'), ('Senaki', 'No', 'Samegrelo-Zemo Svaneti', 'Georgia'), ('Sighnaghi', 'No', 'Kakheti', 'Georgia'), ('Sukhumi', 'No', 'Sukhumi District', 'Georgia'), ('Tbilisi', 'No', 'Tbilisi\xa0(capital region)', 'Georgia'), ('Telavi', 'No', 'Kakheti', 'Georgia'), ('Terjola', 'No', 'Imereti', 'Georgia'), ('Tetritsqaro', 'No', 'Kvemo Kartli', 'Georgia'), ('Tkibuli', 'No', 'Imereti', 'Georgia'), ('Tkvarcheli', 'No', 'Ochamchire District', 'Georgia'), ('Tsageri', 'No', 'Racha-Lechkhumi and Kvemo Svaneti', 'Georgia'), ('Tsalenjikha', 'No', 'Samegrelo-Zemo Svaneti', 'Georgia'), ('Tsalka', 'No', 'Kvemo Kartli', 'Georgia'), ('Tskhinvali', 'No', 'Gori District', 'Georgia'), ('Tsnori', 'No', 'Kakheti', 'Georgia'), ('Tsqaltubo', 'No', 'Imereti', 'Georgia'), ('Vale', 'No', 'Samtskhe-Javakheti', 'Georgia'), ('Vani', 'No', 'Imereti', 'Georgia'), ('Zestafoni', 'No', 'Imereti', 'Georgia'), ('Zugdidi', 'No', 'Samegrelo-Zemo Svaneti', 'Georgia')]
        
        for data in location_data:
            country = Country.objects.filter(name=data[3]).first()
            if not Cities.objects.filter(name=data[0]).exists():
                city_obj = Cities.objects.create(
                    name=data[0],
                    status='published',
                    is_district=0 if data[1]=='No' else 1
                )
                print(f"City - {data[0]} with id = {city_obj.id} added!")
            else:
                city_obj = Cities.objects.filter(name=data[0]).last()

            state_obj = States.objects.filter(name=data[2],country_id=country.id)
            
            if state_obj.exists():
                state_obj = States.objects.filter(name=data[2],country_id=country.id).last()
                print(f"State - {data[2]} already exsists!")
            else:
                state_obj = States.objects.create(
                    name=data[2],
                    status='published',
                    country_id = country.id
                )

                print(f"State - {data[2]} with id = {state_obj.id} added!")
            
            cs_obj = CityStates.objects.filter(city_id=city_obj.id, state_id=state_obj.id)
            if cs_obj.exists():
                cs_obj = CityStates.objects.filter(city_id=city_obj.id, state_id=state_obj.id).last()
                print(f"entry exists for city - {data[2]} and state {data[3]}")
            else:
                cs_obj=CityStates.objects.create(
                    city_id = city_obj.id,
                    state_id = state_obj.id,
                    status = 'published'
                )
                print(f"entry created for city - {data[2]} and state {data[3]}")
            
            loc_obj = Location.objects.filter(city_id=city_obj.id,state_id=state_obj.id,country_id=country.id)
            if loc_obj.exists():
                print(f"entry for location with city - {data[0]},state - {data[2]},country - {data[3]} already there")
                loc_obj = Location.objects.filter(city_id=city_obj.id,state_id=state_obj.id,country_id=country.id).last()
            else:
                loc_obj = Location.objects.create(
                    city_id = city_obj.id,
                    state_id = state_obj.id,
                    country_id = country.id,
                    loc_string = f"{data[0]}, {data[2]}, {data[3]}",
                    status = 'published',
                    from_google = 0
                )
                print(f"entry created for location with city - {data[0]},state - {data[2]},country - {data[3]} ")
        print("Done.")

        

        